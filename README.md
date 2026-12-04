<h1 align="center">Termux Doctor</h1>

<p align="center">Know what is broken. Choose what to fix.</p>

<p align="center">
  <a href="https://github.com/darksasa1-eng/termux-doctor/actions/workflows/tests.yml"><img src="https://github.com/darksasa1-eng/termux-doctor/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-bcf784?style=flat&labelColor=172018" alt="Python 3.10 or newer">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-bcf784?style=flat&labelColor=172018" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://darksasa1-eng.github.io/termux-doctor/">Website</a> &nbsp; / &nbsp;
  <a href="#install">Install</a> &nbsp; / &nbsp;
  <a href="#use">Usage</a> &nbsp; / &nbsp;
  <a href="https://github.com/darksasa1-eng/termux-doctor/issues">Report a problem</a>
</p>

<p align="center"><img src="docs/assets/terminal.gif" width="900" alt="Animated Termux Doctor terminal demo showing Python, Git, and home-directory checks"></p>

<p align="center"><sub>Recorded results from selected checks on Linux. Device results will vary.</sub></p>

Read-only Termux diagnostics for Android developers. Check Python, Node.js, Git, native build tools, storage, and permissions without changing your setup.

| Diagnose | Understand | Stay in control |
| :--- | :--- | :--- |
| 14 focused environment checks | Clear findings and private JSON reports | Preview fixes before explicit approval |

No third-party runtime dependencies. No telemetry. Network checks are opt-in.

## Install

Run inside Termux with Python 3.10 or newer. Keep the checkout in your Termux home directory.

```sh
pkg install python python-pip git
git clone https://github.com/darksasa1-eng/termux-doctor.git
cd termux-doctor
python -m venv .venv
. .venv/bin/activate
python -m pip install .
termux-doctor
```

Activate `.venv` again in future sessions. This project is installed from source, not a verified PyPI release.

## Use

| Command | Purpose |
| :--- | :--- |
| `termux-doctor` | Scan your environment |
| `termux-doctor scan --only python git` | Run selected checks |
| `termux-doctor scan --output report.json` | Save a private JSON report |
| `termux-doctor scan --network` | Enable the optional DNS check |
| `termux-doctor scan --strict` | Return a nonzero exit code for warnings |
| `termux-doctor checks` | List all check identifiers |

### Preview, then apply

```sh
termux-doctor fix install-git
termux-doctor fix install-git --apply
```

The first command only previews. The second asks you to type `apply`. Fixes run only inside Termux and can install packages or request storage access. Use `termux-doctor fix --help` to list available fixes.

Missing optional tools are warnings, not a requirement to install everything. Review reports before sharing; automated redaction is not infallible. Full command options are available through `termux-doctor scan --help`.

## Status

Alpha release. Automated tests cover portable checks and mocked Android behavior; real-device Termux validation is still needed. Independent project, not affiliated with Termux.

[Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT License](LICENSE) · Built by [Sasa Dev](https://github.com/darksasa1-eng)
