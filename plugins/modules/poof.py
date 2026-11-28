#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Francesco Pira
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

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

import json
import os
import re

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url


def normalize_version(version):
    return version[1:] if version.startswith('v') else version


def parse_package_spec(spec):
    repo, separator, tag = spec.strip().partition('@')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Expected owner/repo or owner/repo@tag')
    if separator and (not tag or tag in ('.', '..') or re.search(r'[/\\\s@]', tag)):
        raise ValueError('Tag must be a nonempty single path component')
    return repo, tag if separator else None


def parse_poof_list(stdout):
    installed = {}
    for line in stdout.splitlines():
        match = re.match(r'^\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\s+(.+?)\s*$', line)
        if match:
            installed[match.group(1)] = [normalize_version(v.strip()) for v in match.group(2).split(',')]
    return installed


def command(module, binary, args, env):
    rc, out, err = module.run_command([binary] + args, environ_update=env)
    if rc:
        module.fail_json(msg='poof command failed', cmd=[binary] + args, rc=rc, stdout=out, stderr=err)
    return out, err


def query_installed(module, binary, env):
    out, _ = command(module, binary, ['list'], env)
    return parse_poof_list(out)


def query_directories(module, binary, env):
    out, _ = command(module, binary, ['info'], env)
    directories = {}
    for key, label in (('data', 'Data dir'), ('bin', 'Bin dir')):
        match = re.search(r'^\s*' + label + r'\s*:\s*(.+)$', out, re.MULTILINE)
        if not match:
            module.fail_json(msg='Cannot determine poof directories from poof info')
        directories[key] = match.group(1).strip()
    return directories


def version_active(directories, repo, version):
    nest = os.path.join(directories['data'], 'github.com', repo, version)
    binaries = []
    for root, _, files in os.walk(nest):
        for name in files:
            path = os.path.join(root, name)
            if not os.path.islink(path) and os.access(path, os.X_OK):
                binaries.append(path)
    return bool(binaries) and all(
        os.path.islink(os.path.join(directories['bin'], os.path.basename(path))) and
        os.path.realpath(os.path.join(directories['bin'], os.path.basename(path))) == os.path.realpath(path)
        for path in binaries
    )


def latest_tag(module, repo, token):
    headers = {'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    response, info = fetch_url(module, 'https://api.github.com/repos/' + repo + '/releases/latest',
                               headers=headers, timeout=30)
    if info['status'] != 200:
        module.fail_json(msg='Cannot query latest GitHub release', status=info['status'])
    try:
        tag = json.loads(response.read())['tag_name']
        parse_package_spec(repo + '@' + tag)
        return tag
    except (ValueError, KeyError, TypeError):
        module.fail_json(msg='Invalid latest GitHub release response')
    finally:
        response.close()


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type='str', required=True),
            state=dict(type='str', default='present', choices=['present', 'latest', 'absent']),
            executable=dict(type='path', default='poof'),
            github_token=dict(type='str', no_log=True),
        ), supports_check_mode=True,
    )
    result = dict(changed=False, stdout='', stderr='')
    try:
        repo, tag = parse_package_spec(module.params['name'])
    except ValueError as error:
        module.fail_json(msg=str(error))
    state = module.params['state']
    if state == 'latest' and tag is not None:
        module.fail_json(msg="Cannot combine state='latest' with a pinned version")
    binary = module.get_bin_path(module.params['executable'], required=True, opt_dirs=[
        os.path.expanduser('~/.local/bin'), os.path.expanduser('~/.local/share/poof/bin')])
    token = module.params['github_token'] or os.environ.get('GITHUB_TOKEN')
    env = {'GITHUB_TOKEN': token} if token else {}
    versions = query_installed(module, binary, env).get(repo, [])
    if state == 'absent':
        version = normalize_version(tag) if tag else None
        result['changed'] = bool(versions) and (version is None or version in versions)
        if result['changed'] and not module.check_mode:
            args = ['uninstall', repo, '--yes'] + (['--version', version] if version else ['--all'])
            result['stdout'], result['stderr'] = command(module, binary, args, env)
        module.exit_json(**result)
    if state == 'latest':
        tag = latest_tag(module, repo, token)
    elif tag is None and versions:
        directories = query_directories(module, binary, env)
        if any(version_active(directories, repo, version) for version in versions):
            module.exit_json(**result)
        tag = versions[-1]
    if tag:
        version = normalize_version(tag)
        directories = query_directories(module, binary, env)
        installed = version in versions
        result['changed'] = not installed or not version_active(directories, repo, version)
        if result['changed'] and not module.check_mode:
            if not installed:
                out, err = command(module, binary, ['install', repo, '--tag', tag], env)
                result['stdout'] += out
                result['stderr'] += err
            out, err = command(module, binary, ['use', repo, version], env)
            result['stdout'] += out
            result['stderr'] += err
    elif not versions:
        result['changed'] = True
        if not module.check_mode:
            result['stdout'], result['stderr'] = command(module, binary, ['install', repo], env)
    module.exit_json(**result)


def main():
    run_module()


if __name__ == '__main__':
    main()
