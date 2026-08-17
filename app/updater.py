"""Check for, download, and launch app updates.

Two release sources are supported:

* GitHub Releases API, e.g. https://api.github.com/repos/OWNER/REPO/releases/latest
* A plain JSON manifest: {"version": "1.1.0", "url": "...", "notes": "...", "sha256": "..."}
"""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from app.system_tools import CREATE_NO_WINDOW
from app.version import get_version, is_newer

DOWNLOAD_CHUNK = 64 * 1024
INSTALLER_SUFFIX = ".exe"


class UpdateError(Exception):
    """Raised when an update cannot be checked, downloaded, or verified."""


@dataclass
class UpdateInfo:
    version: str
    download_url: str
    notes: str = ""
    sha256: str = ""


def _parse_github_release(payload: dict) -> UpdateInfo | None:
    version = str(payload.get("tag_name") or payload.get("name") or "").strip()
    if not version:
        return None

    for asset in payload.get("assets") or []:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if name.lower().endswith(INSTALLER_SUFFIX) and url:
            return UpdateInfo(
                version=version,
                download_url=url,
                notes=str(payload.get("body") or "").strip(),
            )
    return None


def _parse_manifest(payload: dict) -> UpdateInfo | None:
    version = str(payload.get("version") or "").strip()
    url = str(payload.get("url") or payload.get("download_url") or "").strip()
    if not version or not url:
        return None

    return UpdateInfo(
        version=version,
        download_url=url,
        notes=str(payload.get("notes") or "").strip(),
        sha256=str(payload.get("sha256") or "").strip(),
    )


def fetch_release(update_url: str) -> UpdateInfo:
    """Read the configured release source and return the published version."""
    if not update_url.strip():
        raise UpdateError("No update source configured. Set 'update_url' in config.json.")

    try:
        response = requests.get(
            update_url,
            timeout=15,
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        payload = response.json()
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        if status == 404:
            raise UpdateError(
                "No GitHub release was found.\n\n"
                "Publish a release with PCInfoWidget-Setup.exe attached.\n"
                "If the repository is private, make it public — "
                "GitHub hides releases from the updater until then."
            ) from error
        raise UpdateError(f"Could not reach the update server.\n{error}") from error
    except requests.RequestException as error:
        raise UpdateError(f"Could not reach the update server.\n{error}") from error
    except ValueError as error:
        raise UpdateError("The update source did not return valid JSON.") from error

    if not isinstance(payload, dict):
        raise UpdateError("The update source did not return a release object.")

    info = _parse_github_release(payload) if "tag_name" in payload else _parse_manifest(payload)
    if info is None:
        raise UpdateError("The update source is missing a version or installer URL.")

    return info


def check_for_update(update_url: str, current_version: str | None = None) -> UpdateInfo | None:
    """Return release info when the published version is newer, else None."""
    current = current_version or get_version()
    info = fetch_release(update_url)
    return info if is_newer(info.version, current) else None


def download_installer(
    info: UpdateInfo,
    on_progress: Callable[[int], None] | None = None,
) -> Path:
    """Download the installer to a temp file, verifying the hash when provided."""
    target_dir = Path(tempfile.gettempdir()) / "PCInfoWidget-update"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"PCInfoWidget-Setup-{info.version}{INSTALLER_SUFFIX}"

    digest = hashlib.sha256()
    downloaded = 0

    try:
        with requests.get(info.download_url, stream=True, timeout=30) as response:
            response.raise_for_status()
            total = int(response.headers.get("Content-Length") or 0)

            with target.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=DOWNLOAD_CHUNK):
                    if not chunk:
                        continue
                    handle.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    if on_progress and total:
                        on_progress(min(100, int(downloaded * 100 / total)))
    except requests.RequestException as error:
        raise UpdateError(f"Download failed.\n{error}") from error
    except OSError as error:
        raise UpdateError(f"Could not write the installer.\n{error}") from error

    if info.sha256 and digest.hexdigest().lower() != info.sha256.lower():
        target.unlink(missing_ok=True)
        raise UpdateError("The downloaded installer failed its checksum check.")

    if on_progress:
        on_progress(100)
    return target


def launch_installer(installer: Path) -> None:
    """Start the installer and return; the caller should exit so files are free."""
    try:
        subprocess.Popen(
            [
                str(installer),
                "/SILENT",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
                "/NORESTART",
            ],
            creationflags=CREATE_NO_WINDOW,
            close_fds=True,
        )
    except OSError as error:
        raise UpdateError(f"Could not start the installer.\n{error}") from error
