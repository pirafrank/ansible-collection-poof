#!/usr/bin/python
# -*- coding: utf-8 -*-

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: poof
short_description: Manage userspace GitHub release binaries via poof
version_added: "1.0.0"
description:
  - Install, upgrade, switch, or remove pre-built GitHub release binaries in userspace using poof.
author:
  - Francesco Pira (@pirafrank)
options:
  name:
    description:
      - GitHub repository slug, optionally pinned with a tag (e.g., C(owner/repo) or C(owner/repo@v1.0.0)).
      - Pinning with C(@tag) is not allowed when C(state=latest).
    type: str
    required: true
  state:
    description:
      - Desired state of the package.
      - C(present) ensures the package (and optional pinned version) is installed and active.
      - C(latest) installs the package if missing, or upgrades it to the newest GitHub release.
      - C(absent) removes the package (or specific pinned version).
    type: str
    choices: [ present, latest, absent ]
    default: present
  executable:
    description:
      - Path to the C(poof) binary.
    type: path
    default: poof
  github_token:
    description:
      - Optional GitHub personal access token to avoid API rate limits.
    type: str
    required: false
    no_log: true
'''

EXAMPLES = r'''
- name: Install latest version if not already installed
  pirafrank.poof.poof:
    name: pirafrank/vault-conductor
    state: present

- name: Upgrade a tool to its newest GitHub release
  pirafrank.poof.poof:
    name: pirafrank/vault-conductor
    state: latest
    github_token: "{{ lookup('env', 'GITHUB_TOKEN') }}"

- name: Install and activate a specific pinned version
  pirafrank.poof.poof:
    name: ms-jpq/sad@v0.4.32
    state: present

- name: Remove a package installed via poof
  pirafrank.poof.poof:
    name: pirafrank/vault-conductor
    state: absent
'''

RETURN = r'''
stdout:
  description: Standard output from the poof command.
  type: str
  returned: when a command is executed
stderr:
  description: Standard error from the poof command.
  type: str
  returned: when a command is executed
'''

import os
import re
from ansible.module_utils.basic import AnsibleModule


def parse_package_spec(spec):
    if '@' in spec:
        repo, version = spec.split('@', 1)
        return repo.strip(), version.strip()
    return spec.strip(), None


def parse_poof_list(stdout):
    installed = {}
    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(('NAME', 'REPO', '---', '===')):
            continue

        repo_match = re.search(r'([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)', line)
        if not repo_match:
            continue

        repo = repo_match.group(1)
        rest = line[repo_match.end():].strip()

        versions = []
        active = None
        for token in re.split(r'[\s,]+', rest):
            cleaned = token.strip('()*[]')
            if not cleaned or cleaned.lower() in ('installed', 'active', 'current', '->'):
                continue
            if token.startswith('*') or '(active)' in token.lower() or '(current)' in token.lower():
                active = cleaned
            versions.append(cleaned)

        if repo not in installed:
            installed[repo] = {'versions': [], 'active': None}

        installed[repo]['versions'].extend(versions)
        if active:
            installed[repo]['active'] = active

    return installed


def detect_upgrade_command(module, poof_bin, env):
    rc, out, err = module.run_command([poof_bin, '--help'], environ_update=env)
    help_text = f"{out}\n{err}".lower()

    subcmd = None
    for candidate in ('update', 'upgrade'):
        if re.search(rf'\b{candidate}\b', help_text):
            subcmd = candidate
            break

    if not subcmd:
        return None, None

    rc_sub, sub_out, sub_err = module.run_command([poof_bin, subcmd, '--help'], environ_update=env)
    sub_help = f"{sub_out}\n{sub_err}".lower()

    dry_flag = None
    for flag in ('--check', '--dry-run'):
        if flag in sub_help:
            dry_flag = flag
            break

    return subcmd, dry_flag


def query_installed(module, poof_bin, env):
    rc, list_out, list_err = module.run_command([poof_bin, 'list'], environ_update=env)
    if rc != 0:
        module.fail_json(
            msg=f"Failed to query installed packages via '{poof_bin} list'",
            rc=rc,
            stdout=list_out,
            stderr=list_err
        )
    return parse_poof_list(list_out)


def run_module():
    module_args = dict(
        name=dict(type='str', required=True),
        state=dict(type='str', default='present', choices=['present', 'latest', 'absent']),
        executable=dict(type='path', default='poof'),
        github_token=dict(type='str', required=False, no_log=True),
    )

    result = dict(
        changed=False,
        stdout='',
        stderr='',
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True
    )

    name = module.params['name']
    state = module.params['state']
    executable = module.params['executable']
    github_token = module.params['github_token']

    repo, requested_version = parse_package_spec(name)

    if state == 'latest' and requested_version:
        module.fail_json(
            msg=f"Cannot combine state='latest' with a pinned version ('{name}'). Pass '{repo}' without '@{requested_version}'."
        )

    poof_bin = module.get_bin_path(
        executable,
        required=True,
        opt_dirs=[
            os.path.expanduser('~/.local/bin'),
            os.path.expanduser('~/.local/share/poof/bin'),
        ]
    )

    env = os.environ.copy()
    if github_token:
        env['GITHUB_TOKEN'] = github_token

    installed = query_installed(module, poof_bin, env)
    pkg_info = installed.get(repo)

    if state == 'present':
        if requested_version:
            already_installed = (
                pkg_info is not None and
                requested_version in pkg_info['versions']
            )
            already_active = (
                already_installed and
                (pkg_info['active'] == requested_version or len(pkg_info['versions']) == 1)
            )

            if already_installed and already_active:
                module.exit_json(**result)

            result['changed'] = True
            if module.check_mode:
                module.exit_json(**result)

            if not already_installed:
                rc, out, err = module.run_command(
                    [poof_bin, 'install', f"{repo}@{requested_version}"],
                    environ_update=env
                )
                result['stdout'] = out
                result['stderr'] = err
                if rc != 0:
                    module.fail_json(msg=f"Failed to install {repo}@{requested_version}", rc=rc, **result)

            rc, use_out, use_err = module.run_command(
                [poof_bin, 'use', f"{repo}@{requested_version}"],
                environ_update=env
            )
            if rc == 0:
                result['stdout'] += use_out
                result['stderr'] += use_err

        else:
            if pkg_info is not None:
                module.exit_json(**result)

            result['changed'] = True
            if module.check_mode:
                module.exit_json(**result)

            rc, out, err = module.run_command(
                [poof_bin, 'install', repo],
                environ_update=env
            )
            result['stdout'] = out
            result['stderr'] = err
            if rc != 0:
                module.fail_json(msg=f"Failed to install {repo}", rc=rc, **result)

    elif state == 'latest':
        if pkg_info is None:
            result['changed'] = True
            if module.check_mode:
                module.exit_json(**result)

            rc, out, err = module.run_command(
                [poof_bin, 'install', repo],
                environ_update=env
            )
            result['stdout'] = out
            result['stderr'] = err
            if rc != 0:
                module.fail_json(msg=f"Failed to install {repo}", rc=rc, **result)

            module.exit_json(**result)

        subcmd, dry_flag = detect_upgrade_command(module, poof_bin, env)
        if not subcmd:
            module.fail_json(
                msg=f"'{poof_bin}' does not appear to support 'update' or 'upgrade' subcommands."
            )

        if module.check_mode:
            if dry_flag:
                rc, out, err = module.run_command(
                    [poof_bin, subcmd, dry_flag, repo],
                    environ_update=env
                )
                result['stdout'] = out
                result['stderr'] = err
                if rc != 0:
                    module.fail_json(msg=f"Dry-run {subcmd} failed for {repo}", rc=rc, **result)

                combined = f"{out}\n{err}".lower()
                up_to_date_markers = ('up to date', 'up-to-date', 'already latest', 'no updates')
                result['changed'] = not any(marker in combined for marker in up_to_date_markers)
            else:
                result['changed'] = True

            module.exit_json(**result)

        before_versions = set(pkg_info['versions'])
        before_active = pkg_info['active']

        rc, out, err = module.run_command(
            [poof_bin, subcmd, repo],
            environ_update=env
        )
        result['stdout'] = out
        result['stderr'] = err
        if rc != 0:
            module.fail_json(msg=f"Failed to {subcmd} {repo}", rc=rc, **result)

        after_installed = query_installed(module, poof_bin, env).get(repo, {'versions': [], 'active': None})
        after_versions = set(after_installed['versions'])
        after_active = after_installed['active']

        if after_versions != before_versions or after_active != before_active:
            result['changed'] = True

    elif state == 'absent':
        if pkg_info is None:
            module.exit_json(**result)

        if requested_version and requested_version not in pkg_info['versions']:
            module.exit_json(**result)

        result['changed'] = True
        if module.check_mode:
            module.exit_json(**result)

        target = f"{repo}@{requested_version}" if requested_version else repo
        rc, out, err = module.run_command(
            [poof_bin, 'uninstall', target],
            environ_update=env
        )
        result['stdout'] = out
        result['stderr'] = err
        if rc != 0:
            module.fail_json(msg=f"Failed to uninstall {target}", rc=rc, **result)

    module.exit_json(**result)


def main():
    run_module()


if __name__ == '__main__':
    main()
