import argparse
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

from termux_doctor import __version__
from termux_doctor.core import CHECKS, FIXES, Context, diagnose, execute_fix, report


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, f"termux-doctor: {message}\n")


def positive_timeout(value):
    try:
        number = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("timeout must be a number") from error
    if not 0 < number <= 120:
        raise argparse.ArgumentTypeError("timeout must be between 0 and 120 seconds")
    return number


def build_parser():
    parser = Parser(prog="termux-doctor", description="Diagnose your Termux development environment without changing it.")
    parser.add_argument("--version", action="version", version=f"termux-doctor {__version__}")
    commands = parser.add_subparsers(dest="command")
    scan = commands.add_parser("scan", help="Run read-only environment diagnostics")
    scan.add_argument("--json", action="store_true", help="Print a machine-readable report")
    scan.add_argument("--output", type=Path, help="Save a private JSON report to this path")
    scan.add_argument("--network", action="store_true", help="Allow a DNS lookup for packages.termux.dev")
    scan.add_argument("--timeout", type=positive_timeout, default=5.0, help="Per-command timeout in seconds, up to 120")
    scan.add_argument("--only", nargs="+", choices=tuple(CHECKS), help="Run only the named checks")
    scan.add_argument("--strict", action="store_true", help="Return exit code 1 for warnings as well as failures")
    commands.add_parser("checks", help="List diagnostic check identifiers")
    fix = commands.add_parser("fix", help="Preview an allowlisted fix; changes require --apply")
    fix.add_argument("identifier", choices=tuple(FIXES))
    fix.add_argument("--apply", action="store_true", help="Request execution of the displayed command")
    fix.add_argument("--yes", action="store_true", help="Explicitly approve execution without an interactive prompt")
    return parser


def write_report(path, payload):
    path = path.expanduser()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".termux-doctor-", delete=False) as handle:
            temporary = Path(handle.name)
            os.chmod(temporary, 0o600)
            handle.write(payload + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def render(findings):
    lines = [f"Termux Doctor {__version__}", "Read-only environment diagnostics", ""]
    for finding in findings:
        lines.append(f"[{finding.status.upper()}] {finding.title}")
        lines.append(f"  {finding.detail}")
        if finding.remedy:
            lines.append(f"  Next: {finding.remedy}")
        if finding.fix:
            lines.append(f"  Preview: termux-doctor fix {finding.fix}")
        lines.append("")
    summary = report(findings)["summary"]
    lines.append(" | ".join(f"{status.upper()} {count}" for status, count in summary.items()))
    lines.append("A passing check is not a security audit or a guarantee of project compatibility.")
    return "\n".join(lines)


def main(argv=None):
    parser = build_parser()
    values = list(sys.argv[1:] if argv is None else argv)
    if not values:
        values = ["scan"]
    args = parser.parse_args(values)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "checks":
        print("\n".join(CHECKS))
        return 0
    if args.command == "fix":
        if args.yes and not args.apply:
            parser.error("--yes requires --apply")
        context = Context.detect()
        try:
            command, _ = execute_fix(args.identifier, context)
            print(f"Command: {shlex.join(command)}")
            if not args.apply:
                print("Preview only. Add --apply to request execution.")
                return 0
            print("This command may install packages, refresh the package index, or request Android storage access.")
            approved = args.yes
            if not approved and sys.stdin.isatty():
                approved = input("Type apply to continue: ").strip() == "apply"
            if not approved:
                print("Cancelled. No changes were made.")
                return 2
            _, code = execute_fix(args.identifier, context, approved=True)
            if code:
                print("The fix command did not complete successfully. Review its output.", file=sys.stderr)
                return 1
            print("Command completed. Run termux-doctor scan to check the environment again.")
            return 0
        except (OSError, ValueError):
            print("Fix unavailable. Use Termux and verify that the required executable is on PATH.", file=sys.stderr)
            return 2
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.", file=sys.stderr)
            return 130
    context = Context.detect(args.network, args.timeout)
    findings = diagnose(context, args.only)
    payload = json.dumps(report(findings), indent=2, ensure_ascii=True)
    if args.output:
        try:
            write_report(args.output, payload)
        except OSError:
            print("Could not write report. Verify the destination directory and permissions.", file=sys.stderr)
            return 2
    print(payload if args.json else render(findings))
    return int(any(item.status == "fail" or args.strict and item.status == "warn" for item in findings))


def entrypoint():
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        raise SystemExit(130)
    except BrokenPipeError:
        raise SystemExit(0)
