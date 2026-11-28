# Ansible Collection: `pirafrank.poof`

An Ansible Collection for installing [poof](https://github.com/pirafrank/poof) and declaratively managing pre-built GitHub release binaries in userspace without `root` privileges.

## Included Content

- **Module:** `pirafrank.poof.poof` — Manage GitHub release binaries (`state: present | latest | absent`) with full `--check` mode support.
- **Role:** `pirafrank.poof.setup` — Bootstrap `poof`, configure user shell `PATH` entries, and install a list of packages.

## Installation

```bash
ansible-galaxy collection install pirafrank.poof
```

## Quick Start

### Using the Role

```yaml
- name: Provision userspace CLI tools
  hosts: workstations
  become: false
  roles:
    - role: pirafrank.poof.setup
      vars:
        poof_github_token: "{{ lookup('env', 'GITHUB_TOKEN') }}"
        poof_packages:
          - "pirafrank/vault-conductor"
          - "ms-jpq/sad@v0.4.32"
          - name: "sharkdp/bat"
            state: latest
```

### Using the Module Directly

```yaml
- name: Manage individual tools with pirafrank.poof.poof
  hosts: workstations
  become: false
  tasks:
    - name: Ensure latest release is installed
      pirafrank.poof.poof:
        name: pirafrank/vault-conductor
        state: latest
```

## Development

Install `ansible-dev-tools` and `molecule-plugins[docker]`; Docker must be running.
Build and install the local collection before linting so its module resolves:

```bash
ansible-galaxy collection build --force
ansible-galaxy collection install pirafrank-poof-1.0.0.tar.gz --force
python -m unittest discover -s tests/unit -v
ansible-lint
cd extensions
molecule test
```

Set `MOLECULE_DISTRO` and `MOLECULE_IMAGE` to select another test image.
Set `GITHUB_TOKEN` to avoid GitHub API rate limits during integration tests.

## Requirements and supported platforms

Requires Ansible Core **2.18.0 or later**, a supported Python on the target,
and poof 0.6 or later for package management. CI tests exactly Ansible Core
2.18.0 and the 2.22 series. Linux integration runs on Ubuntu 24.04, Debian 12,
and Fedora 41. macOS support is covered by a native macOS 15 CI job; its first
successful run is required before publication. Other macOS versions and
architectures are not yet verified by this collection's CI.

Run `ansible-playbook -i localhost, tests/integration/bootstrap.yml` to test
custom-path self-updates without accessing GitHub. Run
`ansible-playbook -i localhost, tests/integration/check.yml --check` for fresh-host
check-mode coverage.
The native macOS integration play is `tests/integration/macos.yml` and downloads
real GitHub releases. These plays use temporary installer/profile paths.

## Releases and license

This collection is licensed under **GPL-3.0-or-later**; see [LICENSE](LICENSE).
The separate poof executable retains its own license.

Before creating a release tag, update `galaxy.yml` and `CHANGELOG.rst`.
The tag must be exactly `v` followed by the collection version (for example,
`v1.0.0`). CI checks this relationship, runs sanity, compatibility, Linux and
macOS integration tests, then publishes the same tested collection archive.
The repository needs the `ANSIBLE_GALAXY_API_KEY` secret for publication.
