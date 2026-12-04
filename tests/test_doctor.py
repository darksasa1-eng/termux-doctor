import argparse
import contextlib
import io
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from termux_doctor.cli import main, positive_timeout, write_report
from termux_doctor.core import CHECKS, FIXES, Context, Finding, check_disk, check_dns, check_home, check_pip, check_platform, check_project_location, check_shared_storage, command_version, diagnose, execute_fix, redact, report, tool_check


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.context = Context(Path("/data/data/com.termux/files/usr"), Path("/home/tester"), True)

    def invoke(self, arguments):
        output = io.StringIO()
        errors = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = main(arguments)
        return code, output.getvalue(), errors.getvalue()

    def test_context_detects_termux_prefix(self):
        with patch.dict(os.environ, {"PREFIX": "/data/data/com.termux/files/usr"}, clear=True):
            self.assertTrue(Context.detect().termux)

    def test_context_detects_secondary_android_profile(self):
        with patch.dict(os.environ, {"PREFIX": "/data/user/0/com.termux/files/usr"}, clear=True):
            self.assertTrue(Context.detect().termux)

    def test_context_does_not_assume_linux_is_termux(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(Context.detect().termux)

    def test_platform_pass(self):
        self.assertEqual(check_platform(self.context).status, "pass")

    def test_platform_warns_outside_termux(self):
        self.assertEqual(check_platform(Context(Path("/usr"), Path("/tmp"), False)).status, "warn")

    def test_redacts_home_and_prefix(self):
        text = redact("/home/tester/project /data/data/com.termux/files/usr/bin", self.context)
        self.assertEqual(text, "$HOME/project $PREFIX/bin")

    def test_redacts_credentials(self):
        text = redact("token=example api_key: example ghp_abcdef123456 github_pat_abcdef123456", self.context)
        self.assertNotIn("example", text)
        self.assertNotIn("ghp_", text)
        self.assertNotIn("github_pat_", text)

    def test_redacts_url_credentials(self):
        self.assertNotIn("user:password", redact("https://user:password@example.org", self.context))

    def test_strips_terminal_escape_control_character(self):
        self.assertNotIn("\x1b", redact("\x1b[31mhello", self.context))

    def test_missing_tool_warns(self):
        with patch("shutil.which", return_value=None):
            finding = tool_check("git", "Git", "install-git")(self.context)
        self.assertEqual(finding.status, "warn")
        self.assertEqual(finding.fix, "install-git")

    def test_version_extracts_only_version(self):
        with patch("shutil.which", return_value="/usr/bin/git"), patch("subprocess.run", return_value=SimpleNamespace(returncode=0, stdout="git version 2.47.3 /private/path", stderr="")):
            self.assertEqual(command_version("git", 5), "2.47.3")

    def test_failed_version_raises(self):
        with patch("shutil.which", return_value="/usr/bin/git"), patch("subprocess.run", return_value=SimpleNamespace(returncode=1)):
            with self.assertRaises(ValueError):
                command_version("git", 5)

    def test_old_node_warns(self):
        with patch("termux_doctor.core.command_version", return_value="18.0.0"):
            self.assertEqual(tool_check("node", "Node.js", "install-node")(self.context).status, "warn")

    def test_current_node_passes(self):
        with patch("termux_doctor.core.command_version", return_value="24.0.0"):
            self.assertEqual(tool_check("node", "Node.js", "install-node")(self.context).status, "pass")

    def test_pip_is_checked_with_active_interpreter(self):
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(check_pip(self.context).status, "pass")
            self.assertIn("pip", run.call_args.args[0])

    def test_missing_pip_warns(self):
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=1)):
            self.assertEqual(check_pip(self.context).status, "warn")

    def test_low_disk_fails(self):
        with patch("shutil.disk_usage", return_value=SimpleNamespace(free=100)):
            self.assertEqual(check_disk(self.context).status, "fail")

    def test_medium_disk_warns(self):
        with patch("shutil.disk_usage", return_value=SimpleNamespace(free=500 * 1024 ** 2)):
            self.assertEqual(check_disk(self.context).status, "warn")

    def test_sufficient_disk_passes(self):
        with patch("shutil.disk_usage", return_value=SimpleNamespace(free=4 * 1024 ** 3)):
            self.assertEqual(check_disk(self.context).status, "pass")

    def test_home_is_checked_without_creating_files(self):
        with tempfile.TemporaryDirectory() as directory:
            context = Context(Path("/usr"), Path(directory), False)
            self.assertEqual(check_home(context).status, "pass")
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_shared_storage_skipped_on_linux(self):
        self.assertEqual(check_shared_storage(Context(Path("/usr"), Path("/tmp"), False)).status, "skip")

    def test_missing_shared_storage_warns(self):
        with patch.object(Path, "is_dir", return_value=False):
            self.assertEqual(check_shared_storage(self.context).fix, "setup-storage")

    def test_shared_project_warns(self):
        with patch.object(Path, "cwd", return_value=Path("/storage/emulated/0/project")):
            self.assertEqual(check_project_location(self.context).status, "warn")

    def test_network_is_disabled_by_default(self):
        with patch("subprocess.run") as run:
            self.assertEqual(check_dns(self.context).status, "skip")
            run.assert_not_called()

    def test_opt_in_dns_uses_bounded_subprocess(self):
        context = Context(self.context.prefix, self.context.home, True, True, 2)
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(check_dns(context).status, "pass")
            self.assertEqual(run.call_args.kwargs["timeout"], 2)

    def test_dns_failure_warns(self):
        context = Context(self.context.prefix, self.context.home, True, True)
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=1)):
            self.assertEqual(check_dns(context).status, "warn")

    def test_timeout_becomes_finding(self):
        with patch.dict(CHECKS, {"test": lambda context: (_ for _ in ()).throw(subprocess.TimeoutExpired("test", 1))}):
            self.assertEqual(diagnose(self.context, ["test"])[0].status, "warn")

    def test_os_error_never_discloses_raw_exception(self):
        def broken(context):
            raise OSError("password=private")
        with patch.dict(CHECKS, {"test": broken}):
            self.assertNotIn("private", diagnose(self.context, ["test"])[0].detail)

    def test_summary_counts_and_schema(self):
        result = report([Finding("one", "pass", "One", "Ready"), Finding("two", "warn", "Two", "Missing")])
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["summary"], {"pass": 1, "warn": 1, "fail": 0, "skip": 0})

    def test_fix_defaults_to_preview(self):
        with patch("subprocess.run") as run:
            command, code = execute_fix("install-git", self.context)
            self.assertEqual(command, ("pkg", "install", "git"))
            self.assertIsNone(code)
            run.assert_not_called()

    def test_fix_rejects_unknown_identifier(self):
        with self.assertRaises(ValueError):
            execute_fix("arbitrary-command", self.context, True)

    def test_fix_cannot_run_outside_termux(self):
        with self.assertRaises(ValueError):
            execute_fix("install-git", Context(Path("/usr"), Path("/tmp"), False), True)

    def test_approved_fix_uses_argument_array(self):
        with patch("shutil.which", return_value="/trusted/bin/pkg"), patch("subprocess.run", return_value=SimpleNamespace(returncode=0)) as run:
            _, code = execute_fix("install-git", self.context, True)
            self.assertEqual(code, 0)
            self.assertEqual(run.call_args.args[0], ["/trusted/bin/pkg", "install", "git"])
            self.assertNotIn("shell", run.call_args.kwargs)

    def test_all_fixes_are_argument_tuples(self):
        self.assertTrue(all(isinstance(command, tuple) for command in FIXES.values()))

    def test_json_output_is_parseable(self):
        code, output, _ = self.invoke(["scan", "--only", "python", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["checks"][0]["id"], "python")

    def test_strict_changes_warning_exit_code(self):
        with patch("termux_doctor.cli.diagnose", return_value=[Finding("test", "warn", "Test", "Warning")]):
            self.assertEqual(self.invoke(["scan"])[0], 0)
            self.assertEqual(self.invoke(["scan", "--strict"])[0], 1)

    def test_failure_returns_one(self):
        with patch("termux_doctor.cli.diagnose", return_value=[Finding("test", "fail", "Test", "Failure")]):
            self.assertEqual(self.invoke(["scan"])[0], 1)

    def test_empty_arguments_run_scan(self):
        with patch("termux_doctor.cli.diagnose", return_value=[]):
            self.assertEqual(self.invoke([])[0], 0)

    def test_report_is_private_and_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            code, _, _ = self.invoke(["scan", "--only", "python", "--output", str(target)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(target.read_text())["tool"], "termux-doctor")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_report_does_not_follow_destination_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "original"
            original.write_text("keep")
            target = Path(directory) / "report.json"
            target.symlink_to(original)
            write_report(target, "{}")
            self.assertEqual(original.read_text(), "keep")
            self.assertFalse(target.is_symlink())

    def test_report_write_error_returns_two(self):
        with patch("termux_doctor.cli.write_report", side_effect=PermissionError):
            self.assertEqual(self.invoke(["scan", "--only", "python", "--output", "report.json"])[0], 2)

    def test_noninteractive_fix_requires_approval(self):
        with patch("termux_doctor.cli.Context.detect", return_value=self.context), patch("sys.stdin.isatty", return_value=False), patch("subprocess.run") as run:
            self.assertEqual(self.invoke(["fix", "install-git", "--apply"])[0], 2)
            run.assert_not_called()

    def test_yes_without_apply_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main(["fix", "install-git", "--yes"])
        self.assertEqual(error.exception.code, 2)

    def test_checks_lists_identifiers(self):
        code, output, _ = self.invoke(["checks"])
        self.assertEqual(code, 0)
        self.assertEqual(set(output.splitlines()), set(CHECKS))

    def test_invalid_timeout_values(self):
        for value in ("0", "-1", "121", "nan", "inf", "invalid"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                positive_timeout(value)


if __name__ == "__main__":
    unittest.main()
