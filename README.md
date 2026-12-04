<p align="center"><img src="docs/brand.svg" alt="Termux Doctor: read-only Android development diagnostics" width="800"></p>

# Termux Doctor

**Find what is broken before you try to fix it.**

A lightweight, open-source Termux troubleshooting CLI for Android developers. Check Python, Node.js, Git, native build tools, storage access, and your project location. Get actionable results instead of another unexplained installation error.

[Quick start](#install-in-termux) · [Commands](#commands) · [Troubleshooting](#common-termux-problems) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

## Why Termux Doctor?

- Read-only diagnostics by default. No surprise package installs or permission changes.
- No third-party Python runtime dependencies.
- Fourteen focused checks with pass, warn, fail, and skip results.
- Explicitly approved fixes from a small command allowlist.
- JSON reports with path and common credential redaction.
- No telemetry. Network checks are opt-in.
- Portable checks work on Linux; Android-specific checks explain when they are skipped.
- MIT licensed. Fork it, improve it, and build on it.

## Install in Termux

Requires Python 3.10 or newer. Use a maintained Termux distribution and follow its installation guidance. The project is currently distributed from this repository, not as a verified PyPI release.

```sh
pkg install python python-pip git
git clone https://github.com/darksasa1-eng/termux-doctor.git
cd termux-doctor
python -m venv .venv
. .venv/bin/activate
python -m pip install .
termux-doctor
```

For future sessions, activate the same virtual environment before running the command. Keep the repository inside the Termux home directory rather than Android shared storage.

## What the output looks like

Illustrative excerpt; results depend on your device:

```text
Termux Doctor 0.1.0
Read-only environment diagnostics

[PASS] Python runtime
  Python 3.13.0 is supported.

[WARN] Git
  git is not on PATH.
  Next: Install git if your project needs it.
  Preview: termux-doctor fix install-git
```

Missing optional tools produce warnings. You do not need to install Node.js or a compiler for a Python-only project.

## Commands

| Command | Behavior |
| :--- | :--- |
| `termux-doctor` | Run the default read-only scan |
| `termux-doctor scan --only python git` | Select checks |
| `termux-doctor scan --json` | Print a versioned JSON report |
| `termux-doctor scan --output report.json` | Save an owner-readable JSON report |
| `termux-doctor scan --network` | Opt in to a DNS lookup |
| `termux-doctor scan --timeout 10` | Set each diagnostic subprocess timeout |
| `termux-doctor scan --strict` | Treat warnings as an unsuccessful scan |
| `termux-doctor checks` | List check identifiers |
| `termux-doctor fix install-git` | Preview a fix without executing it |
| `termux-doctor fix install-git --apply` | Display a fix and request interactive approval |
| `termux-doctor fix install-git --apply --yes` | Explicitly authorize a fix without prompting |
| `termux-doctor --version` | Show the installed version |

Use `python -m termux_doctor` if the console command is not on PATH.

Fixes run only in Termux. Without `--apply`, nothing runs. With `--apply`, type `apply` at the prompt. Noninteractive execution requires both `--apply` and `--yes`. Package tools can still display their own prompts. Package operations are interactive and do not use diagnostic subprocess timeouts.

## Diagnostic coverage

| Identifier | What it checks |
| :--- | :--- |
| `platform` | Whether the runtime appears to be Termux |
| `python` | Active Python version |
| `git` | Git availability and version |
| `node` | Node.js availability and version |
| `pip` | pip availability for the active interpreter |
| `clang` | C and C++ compiler availability |
| `make` | Build automation tool availability |
| `pkg-config` | Native dependency discovery tool availability |
| `disk` | Free space on the home filesystem |
| `home` | Home directory accessibility and writable permission |
| `storage` | Android shared-storage link and read access |
| `project-location` | Whether the current directory is recognized as shared storage |
| `package-manager` | Termux package-manager availability |
| `dns` | Optional DNS resolution for packages.termux.dev |

Home and storage checks inspect access permissions without creating test files. A passing permission check does not guarantee a later write will succeed. The DNS check does not test HTTPS, mirror health, or package signatures.

## Available fixes

| Identifier | Command |
| :--- | :--- |
| `install-git` | `pkg install git` |
| `install-node` | `pkg install nodejs-lts` |
| `install-clang` | `pkg install clang` |
| `install-make` | `pkg install make` |
| `install-pkg-config` | `pkg install pkg-config` |
| `setup-storage` | `termux-setup-storage` |
| `update-index` | `pkg update` |

These commands can change your environment. Review the preview before approving. There is no delete-files fix, automatic upgrade, recursive permission reset, or arbitrary shell-command feature.

## Common Termux problems

### Permission denied in Android shared storage

Android shared storage does not behave like a normal Linux development filesystem. Executables and symbolic links may not work as expected. Keep source code under the Termux home directory. Use `termux-doctor scan --only project-location storage home` to inspect the relevant conditions.

### Python packages fail while building native extensions

Run `termux-doctor scan --only python pip clang make pkg-config disk`. A missing compiler or dependency discovery tool can explain some installation failures. Other failures require project-specific Android support or libraries; this tool does not promise to solve every pip error.

Do not replace Termux-managed pip with `pip install --upgrade pip`. Use the package manager and the Termux project's current guidance.

### Git or Node.js command not found

Run `termux-doctor scan --only git node`. Preview a targeted installation with `termux-doctor fix install-git` or `termux-doctor fix install-node`, then choose whether to apply it.

### Package repository cannot be reached

Run `termux-doctor scan --network --only dns package-manager`. A successful DNS result does not prove the repository is reachable. Check your network, configured mirror, and the official Termux documentation before changing repository settings.

### Shared storage is not linked

Preview `termux-doctor fix setup-storage`. Applying it requests Android storage access. You do not need shared-storage access to develop projects inside the Termux home directory.

## Reports and privacy

The schema is versioned with `schema_version: 1`. Reports contain the tool version, status counts, and structured findings. They do not include raw version-command output, usernames, complete executable paths, environment dumps, or device identifiers.

Report destinations are replaced atomically with owner-only permissions where supported. Existing files at the requested path are replaced. The parent directory must already exist. Review reports before uploading; automated redaction is not a guarantee that all sensitive content has been removed.

## Exit codes

| Code | Meaning |
| :--- | :--- |
| `0` | Scan completed without failures; warnings are allowed unless strict mode is enabled |
| `1` | A failed check, a warning in strict mode, or an unsuccessful fix command |
| `2` | Invalid usage, unavailable fix, declined approval, or report-write failure |
| `130` | Interrupted by the user |

## Development and validation

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The test suite covers diagnostics, command approval, redaction, private report writes, timeouts, exit codes, and network opt-in. The GitHub Actions workflow targets Python 3.10 through 3.14 on Linux. Android-specific behavior is mocked in automated tests; real-device validation is still needed before a stable release.

## Project status

Version 0.1.0 is an alpha release. Runtime dependencies are limited to the Python standard library. Installation and distribution builds require setuptools. The project is independent and is not affiliated with or endorsed by the Termux project.

Useful next contributions include real-device validation, improved Android environment detection, and reproducible native-dependency diagnostics. Please open an issue before proposing a large feature.

Maintained by [Sasa Dev](https://github.com/darksasa1-eng). Licensed under [MIT](LICENSE).
