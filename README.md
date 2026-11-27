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
