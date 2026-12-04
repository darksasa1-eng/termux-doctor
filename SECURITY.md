# Security policy

Termux Doctor is an alpha diagnostic tool, not a security scanner. Only the latest release receives fixes.

Use GitHub private vulnerability reporting on this repository if it is enabled. If it is not enabled, open an issue requesting a private contact without disclosing vulnerability details. Never post credentials or exploit details in a public issue.

Scans do not install packages, change permissions, read shell history, inspect Git credentials, or read environment variable values other than the specific runtime variables needed to identify Termux. Normal process creation still inherits the host environment.

Network checks are disabled by default. The optional DNS check resolves packages.termux.dev through the system resolver; it does not send diagnostic output. Your resolver may observe the lookup. There is no telemetry or automatic update request.

Version checks execute tools found on PATH. Only run the tool in an environment whose executables you trust. This is not a sandbox for malicious binaries.

Reports omit raw subprocess output and redact known home paths, prefix paths, and common credential patterns. Redaction cannot guarantee removal of every secret. Review every report before sharing. Reports saved with --output replace the requested file atomically and use owner-only permissions where the filesystem supports them.

Fixes are a fixed allowlist of argument arrays, never shell strings. Fix execution is disabled outside Termux. The --apply flag requests changes and an interactive confirmation or --yes authorizes them. Package installation may run package-maintainer scripts and contact configured repositories. Android storage setup opens the platform permission flow; granting permission is your decision.
