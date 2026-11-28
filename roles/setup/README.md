# Ansible Role: `pirafrank.poof.setup`

Installs [poof](https://github.com/pirafrank/poof), configures the user's `PATH`, and declaratively manages pre-built GitHub release binaries in userspace without `root` privileges.

## Requirements

- Target host with `curl`, `tar`, and Bash.
- Python 3 on the target host (for the bundled `pirafrank.poof.poof` module).
- Runs in userspace (`become: false`).

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `poof_local_bin_dir` | `~/.local/bin` | Directory where the `poof` binary is installed. |
| `poof_data_bin_dir` | Platform data directory + `/poof/bin` | Directory where `poof` shims/binaries are linked. |
| `poof_executable` | `{{ poof_local_bin_dir }}/poof` | Full path to the `poof` executable. |
| `poof_install_script_url` | Official installer on GitHub | Installer URL; downloaded only for installation or an explicit self-update. |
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

Poof 0.6 or later is required for package management. Pinned tags such as
`@v1.0.0` are normalized to poof's installed version `1.0.0` for switching and
removal. `latest` queries GitHub's latest release API and ensures that version
is installed and active; it also performs this read-only query in check mode.
Activation is checked using poof's reported data and bin directories and their
symlinks. The target must be able to reach GitHub over HTTPS.

The installer runs in a temporary home, then copies the binary to
`poof_executable`, including when that path is customized. With
`poof_self_update: true`, the installer is rerun and a change is reported only
when the resulting binary differs. In check mode a requested self-update is
conservatively reported as changed without downloading a binary.

Requires Ansible Core 2.18.0 or later. CI checks 2.18.0 and the 2.22 series,
with native macOS 15 and Linux integration coverage. Before bootstrap in
check mode, package installation is predicted as changed and absence as
unchanged without invoking the missing executable. Once poof exists, the module
checks actual installed state. License: GPL-3.0-or-later.
