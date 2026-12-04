import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Finding:
    id: str
    status: str
    title: str
    detail: str
    remedy: str = ""
    fix: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class Context:
    prefix: Path
    home: Path
    termux: bool
    network: bool = False
    timeout: float = 5.0

    @classmethod
    def detect(cls, network=False, timeout=5.0):
        prefix = Path(os.environ.get("PREFIX", "/usr"))
        termux = bool(os.environ.get("TERMUX_VERSION")) or str(prefix).startswith(
            "/data/data/com.termux/"
        ) or str(prefix).startswith("/data/user/0/com.termux/")
        return cls(prefix, Path.home(), termux, network, timeout)


FIXES = {
    "install-git": ("pkg", "install", "git"),
    "install-node": ("pkg", "install", "nodejs-lts"),
    "install-clang": ("pkg", "install", "clang"),
    "install-make": ("pkg", "install", "make"),
    "install-pkg-config": ("pkg", "install", "pkg-config"),
    "setup-storage": ("termux-setup-storage",),
    "update-index": ("pkg", "update"),
}


def redact(text, context):
    value = str(text)
    replacements = [(str(context.home), "$HOME"), (str(context.prefix), "$PREFIX")]
    for source, target in sorted(replacements, key=lambda item: len(item[0]), reverse=True):
        if source not in ("/", ".", ""):
            value = value.replace(source, target)
    value = re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b", "[REDACTED]", value)
    value = re.sub(r"(?i)\b(token|password|secret|api[_-]?key)\s*[:=]\s*[^\s,;]+", r"\1=[REDACTED]", value)
    value = re.sub(r"https?://[^\s/@]+:[^\s/@]+@", "[REDACTED_URL]@", value)
    return "".join(char for char in value if char in "\n\t" or ord(char) >= 32 and ord(char) != 127)


def command_version(executable, timeout):
    location = shutil.which(executable)
    if not location:
        return None
    result = subprocess.run(
        [location, "--version"], capture_output=True, text=True,
        timeout=timeout, check=False, errors="replace",
    )
    if result.returncode:
        raise ValueError("The version command returned a nonzero exit status.")
    output = result.stdout.strip() or result.stderr.strip()
    match = re.search(r"\b\d+(?:\.\d+){1,3}(?:[-+][A-Za-z0-9.]+)?", output)
    return match.group(0) if match else "available"


def check_platform(context):
    if context.termux:
        return Finding("platform", "pass", "Termux environment", "Termux application environment detected.")
    return Finding("platform", "warn", "Termux environment", "Running outside Termux. Portable checks remain available; fixes are disabled.", "Run this command inside the Termux Android application for device diagnostics.")


def check_python(context):
    version = platform.python_version()
    if sys.version_info < (3, 10):
        return Finding("python", "fail", "Python runtime", f"Python {version} is below the supported minimum.", "Install Python 3.10 or newer.")
    return Finding("python", "pass", "Python runtime", f"Python {version} is supported.")


def tool_check(name, title, fix, required=False):
    def check(context):
        version = command_version(name, context.timeout)
        if version is None:
            return Finding(name, "fail" if required else "warn", title, f"{name} is not on PATH.", f"Install {name} if your project needs it.", fix)
        if name == "node" and version != "available" and int(version.split(".")[0]) < 22:
            return Finding(name, "warn", title, f"Detected Node.js {version}.", "Use a supported Node.js LTS release compatible with your project.", fix)
        return Finding(name, "pass", title, f"Detected {version}.")
    return check


def check_pip(context):
    result = subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True, text=True, timeout=context.timeout, check=False)
    if result.returncode:
        return Finding("pip", "warn", "Python package installer", "pip is unavailable for this Python interpreter.", "On Termux, install python-pip with pkg. Avoid replacing the system pip with pip install --upgrade pip.")
    return Finding("pip", "pass", "Python package installer", "pip is available for the active Python interpreter.")


def check_disk(context):
    usage = shutil.disk_usage(context.home)
    free = usage.free / (1024 ** 3)
    status = "fail" if free < 0.25 else "warn" if free < 1 else "pass"
    return Finding("disk", status, "Available storage", f"{free:.2f} GiB available on the home filesystem.", "Remove files you no longer need before installing large dependencies." if status != "pass" else "")


def check_home(context):
    writable = context.home.is_dir() and os.access(context.home, os.W_OK | os.X_OK)
    return Finding("home", "pass" if writable else "fail", "Home directory access", "Home directory is accessible and writable." if writable else "Home directory is not accessible or writable.", "Check the Termux application storage and permissions." if not writable else "")


def check_shared_storage(context):
    if not context.termux:
        return Finding("storage", "skip", "Android shared storage", "This check requires Termux.")
    shared = context.home / "storage" / "shared"
    if not shared.is_dir() or not os.access(shared, os.R_OK):
        return Finding("storage", "warn", "Android shared storage", "Shared storage has not been linked or read access is unavailable.", "Grant storage access only if you need shared Android files. Keep source repositories in the Termux home directory.", "setup-storage")
    return Finding("storage", "pass", "Android shared storage", "Shared storage is linked and readable. Write access depends on Android permissions.")


def check_project_location(context):
    cwd = str(Path.cwd().resolve())
    shared = cwd.startswith(("/sdcard/", "/storage/", "/mnt/media_rw/")) or cwd == "/sdcard"
    if shared:
        return Finding("project-location", "warn", "Project filesystem", "The current directory is on Android shared storage.", "Move source code into the Termux home directory. Shared storage can prevent executable permissions and symbolic links.")
    return Finding("project-location", "pass", "Project filesystem", "The current directory is not a recognized Android shared-storage path.")


def check_package_manager(context):
    if not context.termux:
        return Finding("package-manager", "skip", "Termux package manager", "This check requires Termux.")
    if not shutil.which("pkg"):
        return Finding("package-manager", "fail", "Termux package manager", "pkg is missing from PATH.", "Check the Termux installation and shell PATH before installing packages.")
    return Finding("package-manager", "pass", "Termux package manager", "pkg is available. Repository connectivity is not tested by this check.")


def check_dns(context):
    if not context.network:
        return Finding("dns", "skip", "DNS resolution", "Network checks are disabled. Use --network to enable a DNS lookup.")
    command = [sys.executable, "-c", "import socket; socket.getaddrinfo('packages.termux.dev', 443)"]
    result = subprocess.run(command, capture_output=True, text=True, timeout=context.timeout, check=False)
    if result.returncode:
        return Finding("dns", "warn", "DNS resolution", "Could not resolve packages.termux.dev.", "Check your connection, Android private DNS settings, or VPN. This test does not establish repository reachability.")
    return Finding("dns", "pass", "DNS resolution", "packages.termux.dev resolved successfully. HTTPS connectivity was not tested.")


CHECKS: dict[str, Callable[[Context], Finding]] = {
    "platform": check_platform,
    "python": check_python,
    "git": tool_check("git", "Git", "install-git"),
    "node": tool_check("node", "Node.js", "install-node"),
    "pip": check_pip,
    "clang": tool_check("clang", "C and C++ compiler", "install-clang"),
    "make": tool_check("make", "Build automation", "install-make"),
    "pkg-config": tool_check("pkg-config", "Native dependency discovery", "install-pkg-config"),
    "disk": check_disk,
    "home": check_home,
    "storage": check_shared_storage,
    "project-location": check_project_location,
    "package-manager": check_package_manager,
    "dns": check_dns,
}


def diagnose(context, selected=None):
    findings = []
    for identifier in selected if selected is not None else CHECKS:
        try:
            finding = CHECKS[identifier](context)
        except subprocess.TimeoutExpired:
            finding = Finding(identifier, "warn", identifier, "The check exceeded its time limit.", "Retry with a larger --timeout value.")
        except (OSError, ValueError, subprocess.SubprocessError):
            finding = Finding(identifier, "warn", identifier, "The check could not complete safely.", "Verify the executable and filesystem permissions, then retry.")
        findings.append(Finding(**{key: redact(value, context) for key, value in finding.to_dict().items()}))
    return findings


def report(findings):
    from termux_doctor import __version__
    counts = {status: sum(item.status == status for item in findings) for status in ("pass", "warn", "fail", "skip")}
    return {
        "schema_version": 1,
        "tool": "termux-doctor",
        "version": __version__,
        "summary": counts,
        "checks": [item.to_dict() for item in findings],
    }


def execute_fix(identifier, context, approved=False):
    if identifier not in FIXES:
        raise ValueError("Unknown fix identifier.")
    if not context.termux:
        raise ValueError("Fixes can run only inside Termux.")
    command = FIXES[identifier]
    if not approved:
        return command, None
    executable = shutil.which(command[0])
    if executable is None:
        raise ValueError("The required Termux executable is not on PATH.")
    result = subprocess.run([executable, *command[1:]], check=False)
    return command, result.returncode
