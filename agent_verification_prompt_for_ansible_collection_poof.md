# Agent Task: Audit and Verify `ansible-collection-poof.zip`

## 1. Objective
You are tasked with extracting, inspecting, and validating `ansible-collection-poof.zip`. Your goal is to verify that the archive contains a complete, valid, and idiomatic Ansible Collection (`pirafrank.poof`) designed to bootstrap [`poof`](https://github.com/pirafrank/poof) and manage userspace GitHub release binaries without `root` privileges.

---

## 2. Expected Archive Structure
Unzip `ansible-collection-poof.zip` and verify that the root directory `ansible-collection-poof/` contains all 22 expected entries and no extraneous/corrupted files:

```text
ansible-collection-poof/
├── .ansible-lint
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── CHANGELOG.rst
├── LICENSE
├── README.md
├── docs/
│   └── .gitkeep
├── extensions/
│   └── molecule/
│       └── default/
│           ├── Dockerfile.j2
│           ├── converge.yml
│           ├── molecule.yml
│           └── verify.yml
├── galaxy.yml
├── meta/
│   └── runtime.yml
├── plugins/
│   ├── module_utils/
│   │   └── .gitkeep
│   └── modules/
│       └── poof.py
└── roles/
    └── setup/
        ├── README.md
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── main.yml
        └── tasks/
            ├── install_poof.yml
            ├── main.yml
            ├── packages.yml
            └── path.yml
```

---

## 3. Detailed Verification Checklist

### A. Collection Metadata & Packaging (`galaxy.yml` & `meta/runtime.yml`)
1. **`galaxy.yml` Schema & Naming:**
   - `namespace` must be `pirafrank` and `name` must be `poof`.
   - `version` must follow Semantic Versioning (e.g., `1.0.0`).
   - `readme` must point to `README.md`, and `license_file` must point to `LICENSE` (both files must exist at the root).
   - `build_ignore` must exclude `.github`, `.gitignore`, `extensions`, and `*.tar.gz` so test/CI artifacts are not bundled into the Galaxy tarball.
2. **`meta/runtime.yml`:**
   - Must define `requires_ansible` (e.g., `>=2.15.0`).
3. **Build Test (if `ansible-core` is available in your environment):**
   - Run `ansible-galaxy collection build` inside `ansible-collection-poof/`. Verify it succeeds without warnings and produces `pirafrank-poof-1.0.0.tar.gz` (clean up the `.tar.gz` afterward).

### B. Custom Module (`plugins/modules/poof.py`)
Inspect the Python module code thoroughly against Ansible module standards and `poof` CLI behavior:
1. **Metadata & Documentation Strings:**
   - Must have `#!/usr/bin/python` and `# -*- coding: utf-8 -*-` headers plus `from __future__ import absolute_import, division, print_function`.
   - Must contain valid YAML inside `DOCUMENTATION`, `EXAMPLES`, and `RETURN` strings, using the FQCN `pirafrank.poof.poof` in `EXAMPLES`.
   - `github_token` option must have `no_log: true` to prevent secret leakage.
2. **CLI Compatibility with `github.com/pirafrank/poof`:**
   - Verify binary discovery searches `$PATH` as well as `~/.local/bin` and `~/.local/share/poof/bin`.
   - Verify package spec parsing handles both `owner/repo` and pinned `owner/repo@tag`.
   - Verify `state: latest` explicitly rejects pinned `@tag` specs with `module.fail_json(...)`.
   - Verify `state: present` handles unpinned installs (`poof install owner/repo`) and pinned installs/switches (`poof install owner/repo@tag` + `poof use owner/repo@tag`).
   - Verify `state: latest` dynamically detects `update` vs. `upgrade` subcommands and compares `poof list` before and after execution so `changed` is `false` when already up to date.
   - Verify `state: absent` runs `poof uninstall` only when the package/version is actually present.
3. **Check Mode (`--check`):**
   - Confirm `supports_check_mode=True` is passed to `AnsibleModule`.
   - Confirm no mutating `poof install`, `poof use`, `poof update/upgrade`, or `poof uninstall` commands execute when `module.check_mode` is `True`.
4. **Syntax & Sanity Check:**
   - Run `python3 -m py_compile plugins/modules/poof.py` to confirm zero syntax errors.

### C. Setup Role (`roles/setup/`)
1. **Userspace Privilege Model:**
   - Verify no tasks in `roles/setup/tasks/` require `become: true` or write to system-wide directories (`/usr/local/bin`, `/etc/...`). All default paths in `roles/setup/defaults/main.yml` must target `{{ ansible_env.HOME }}/.local/...`.
2. **Task Idempotency & Cross-Shell Support:**
   - `install_poof.yml`: Uses `creates:` or `stat` checks so `install.sh` is not re-downloaded/re-run on subsequent plays unless `poof_self_update: true`.
   - `path.yml`: Checks existing profiles (`~/.bashrc`, `~/.zshrc`), creates `~/.bashrc` only if none exist, and uses `ansible.builtin.blockinfile` with a unique managed block marker (`# {mark} ANSIBLE MANAGED BLOCK - poof PATH`).
   - `packages.yml`: Invokes the module via FQCN `pirafrank.poof.poof` and supports both string items (`"owner/repo"`) and dictionary items (`{ name: "owner/repo", state: "latest" }`).
3. **Documentation:**
   - Verify `roles/setup/README.md` accurately documents every variable in `roles/setup/defaults/main.yml` and all task tags (`poof`, `poof_install`, `poof_path`, `poof_packages`).

### D. Molecule Test Suite (`extensions/molecule/default/`)
1. **Multi-Distro Support:**
   - `Dockerfile.j2` must handle both `apt-get` (Ubuntu/Debian) and `dnf` (Fedora) and configure an unprivileged non-root `tester` user.
   - `molecule.yml` must default to `ubuntu:24.04` while allowing `MOLECULE_DISTRO` and `MOLECULE_IMAGE` overrides, and set `ansible_user: tester` with `ansible_become: false`.
2. **Test Coverage:**
   - `converge.yml` must invoke `pirafrank.poof.setup` with test cases covering `present` (unpinned), `present` (pinned `@tag`), `latest`, and `absent`.
   - `verify.yml` must assert binary existence, `~/.bashrc` `PATH` injection, `poof list` output, `--check` mode accuracy, and `state: absent` idempotency.

### E. CI/CD & Linting (`.github/workflows/ci.yml` & `.ansible-lint`)
1. **Linting:**
   - `.ansible-lint` must use `profile: production` and exclude `extensions/molecule/` if needed.
   - `.github/workflows/ci.yml` must run `ansible-lint` and `ansible-galaxy collection build` before running Molecule.
2. **Matrix & Release Automation:**
   - Verify the Molecule matrix tests Ubuntu 24.04, Debian 12, and Fedora 41 in parallel using `${{ secrets.GITHUB_TOKEN }}`.
   - Verify the Galaxy publish job triggers only on version tags (`refs/tags/v*`) after tests pass and uses `${{ secrets.ANSIBLE_GALAXY_API_KEY }}`.

---

## 4. Required Output Format from You (the Agent)
After completing your inspection, produce a concise audit report structured as follows:
1. **Overall Verdict:** `PASS` or `FAIL` (ready to commit to `github.com/pirafrank/ansible-collection-poof` or requires fixes).
2. **File & Syntax Audit:** Confirmation that all 22 files are present and valid YAML/Python.
3. **Findings & Edge Cases:** Any bugs, discrepancies between `poof`'s actual CLI behavior and `poof.py`, or improvements needed before the initial `v1.0.0` commit.
4. **Recommended Patch (if any):** Exact file diffs if any adjustments are required.