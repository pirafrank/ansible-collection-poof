# Ansible Role: `pirafrank.poof.setup`

Installs [poof](https://github.com/pirafrank/poof), configures the user's `PATH`, and declaratively manages pre-built GitHub release binaries in userspace without `root` privileges.

## Requirements

- Target host with `curl` and POSIX shell (`/bin/sh` or `/bin/bash`).
- Python 3 on the target host (for the bundled `pirafrank.poof.poof` module).
- Runs in userspace (`become: false`).

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `poof_local_bin_dir` | `~/.local/bin` | Directory where the `poof` binary is installed. |
| `poof_data_bin_dir` | `~/.local/share/poof/bin` | Directory where `poof` shims/binaries are linked. |
| `poof_executable` | `{{ poof_local_bin_dir }}/poof` | Full path to the `poof` executable. |
| `poof_self_update` | `false` | Whether to update `poof` itself if already installed. |
| `poof_configure_path` | `true` | Add `poof` bin directories to existing shell profiles. |
| `poof_shell_profiles` | `[~/.bashrc, ~/.zshrc]` | Shell profiles checked and updated when present. |
| `poof_github_token` | `env('GITHUB_TOKEN')` | GitHub PAT to prevent API rate-limiting. |
| `poof_default_state` | `present` | Default state (`present`, `latest`, `absent`) for string items in `poof_packages`. |
| `poof_packages` | `[]` | List of packages to manage (strings or `{ name, state }` dicts). |

## Example Playbook

```yaml
- name: Provision userspace developer CLI tools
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
          - name: "BurntSushi/ripgrep"
            state: absent
```

## Tags

- `poof` — Run the entire role.
- `poof_install` — Only install/update `poof` itself.
- `poof_path` — Only configure shell `PATH` entries.
- `poof_packages` — Only install, upgrade, or remove packages in `poof_packages`.
