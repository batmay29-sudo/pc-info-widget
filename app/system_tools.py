"""Run Windows helper executables without flashing console windows."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _is_32bit_python_on_64bit_windows() -> bool:
    return sys.maxsize <= 2**32 and bool(os.environ.get("PROCESSOR_ARCHITEW6432"))


def resolve_executable(name: str) -> Path | None:
    """Find an executable, handling Sysnative redirection for 32-bit Python."""
    found = shutil.which(name)
    if found:
        return Path(found)

    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    stem = Path(name).stem
    suffix = Path(name).suffix or ".exe"

    candidates = [windir / "System32" / f"{stem}{suffix}"]
    if _is_32bit_python_on_64bit_windows():
        candidates.append(windir / "Sysnative" / f"{stem}{suffix}")

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return None


def _hidden_startupinfo() -> subprocess.STARTUPINFO | None:
    if os.name != "nt":
        return None

    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return startupinfo


def run_hidden(command: list[str], timeout: float) -> subprocess.CompletedProcess | None:
    """Run a command with no visible console window. Returns None on failure."""
    flags = CREATE_NO_WINDOW
    # Prevent a 64-bit console tool launched from 32-bit Python from flashing.
    if os.name == "nt":
        flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            stdin=subprocess.DEVNULL,
            startupinfo=_hidden_startupinfo(),
            creationflags=flags,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return None


def run_powershell(script: str, timeout: float) -> subprocess.CompletedProcess | None:
    powershell = resolve_executable("powershell") or Path("powershell")
    return run_hidden(
        [
            str(powershell),
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            script,
        ],
        timeout=timeout,
    )
