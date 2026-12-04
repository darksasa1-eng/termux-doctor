# Contributing to Termux Doctor

Start with an issue describing a reproducible problem and the smallest useful change. Features should solve a specific Termux development problem without turning the tool into a general system manager.

## Local development

```sh
git clone https://github.com/darksasa1-eng/termux-doctor.git
cd termux-doctor
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Diagnostic contract

Every check returns a Finding with a stable identifier, status, title, detail, and optional remedy and fix identifier. Use pass, warn, fail, or skip. Optional developer tools being absent should produce warnings, not hard failures.

Keep scans read-only. Make network activity opt-in. Bound external diagnostic commands with timeouts. Never include raw subprocess output, secrets, hostnames, or personal paths in reports. Add tests for both successful and unsuccessful paths.

New fixes must be allowlisted argument arrays, disabled outside Termux, and previewed before explicit approval. Do not introduce shell execution, automatic package upgrades, recursive permission changes, or file deletion.

Use English throughout. Do not add code comments, inline annotations used as commentary, or emojis. Prefer descriptive names and small functions.

## Device validation

Linux tests do not prove Android compatibility. Include the Android version, installation source, Python version, and checks exercised when submitting a Termux validation result. Review report output before posting it.
