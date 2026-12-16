import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from typing import Any

from muplayer import __github_repo__
from muplayer.infrastructure.system.paths import get_bin_dir, get_libs_dir

_USER_AGENT = "MuPlayerUpdateChecker/1.0"
_GITHUB_COMMIT_URL = f"https://api.github.com/repos/{__github_repo__}/commits/main"
_RELEASE_DOWNLOAD_BASE = f"https://github.com/{__github_repo__}/releases/latest/download"
_UPDATE_CACHE_KEY = "system:update_check"
_DEFAULT_UPDATE_CACHE_TTL = 43200  # 12 hours

_ASSET_MAP: dict[tuple[str, str], tuple[str, str, str]] = {
    ("linux", "x86_64"): ("libmpv-linux-x86_64.so.2", "qjs-linux-x86_64", "qjs"),
    ("linux", "arm64"): ("libmpv-linux-arm64.so.2", "qjs-linux-arm64", "qjs"),
    ("darwin", "x86_64"): ("libmpv-macos-x86_64.dylib", "qjs-macos-x86_64", "qjs"),
    ("darwin", "arm64"): ("libmpv-macos-arm64.dylib", "qjs-macos-arm64", "qjs"),
    ("windows", "x86_64"): ("libmpv-windows-x86_64.dll", "qjs-windows-x86_64.exe", "qjs.exe"),
}

_LOCAL_LIBMPV_NAMES: dict[str, str] = {
    "linux": "libmpv.so.2",
    "darwin": "libmpv.dylib",
    "windows": "libmpv-2.dll",
}


def is_running_in_venv() -> bool:
    """Returns True if the current Python process is running inside a virtual environment."""
    return sys.prefix != sys.base_prefix


def get_installed_commit_sha(package_name: str = "muplayer") -> str | None:
    """Retrieves the installed commit SHA from PEP 610 metadata."""
    try:
        dist = distribution(package_name)
        direct_url_content = dist.read_text("direct_url.json")
        if not direct_url_content:
            return None
        data = json.loads(direct_url_content)
        return data.get("vcs_info", {}).get("commit_id")
    except (PackageNotFoundError, json.JSONDecodeError, Exception) as e:
        print(f"Debug: Failed to read commit SHA: {e}")
        return None


def check_for_updates() -> tuple[bool, str | None, str | None, str | None]:
    """Queries the GitHub Commits API and compares the installed commit SHA with main.

    Returns:
        (is_update_available, installed_sha, latest_sha, error_message)
    """
    installed_sha = get_installed_commit_sha()
    if not installed_sha:
        return (
            False,
            None,
            None,
            "Could not determine installed commit SHA (not installed via Git URL).",
        )

    try:
        req = urllib.request.Request(
            _GITHUB_COMMIT_URL,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "application/vnd.github.sha",
            },
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            latest_sha = response.read().decode("utf-8").strip()

    except urllib.error.URLError as e:
        return False, installed_sha, None, f"Network error: Could not check for updates ({e.reason})."
    except Exception as e:
        return False, installed_sha, None, f"An unexpected error occurred: {e}"

    is_update_available = installed_sha != latest_sha
    return is_update_available, installed_sha, latest_sha, None


def check_for_updates_cached(
    cache: Any = None,
    ttl_seconds: int = _DEFAULT_UPDATE_CACHE_TTL,
) -> tuple[bool, str | None, str | None, str | None]:
    """Checks for updates using diskcache to avoid hitting GitHub API on every launch."""
    if cache is not None:
        cached = cache.get(_UPDATE_CACHE_KEY)
        if isinstance(cached, tuple) and len(cached) == 3:
            is_available, cached_installed_sha, cached_latest_sha = cached
            if cached_installed_sha and cached_installed_sha == get_installed_commit_sha():
                return is_available, cached_installed_sha, cached_latest_sha, None

    is_available, installed_sha, latest_sha, error = check_for_updates()
    if cache is not None and error is None:
        cache.set(
            _UPDATE_CACHE_KEY,
            (is_available, installed_sha, latest_sha),
            expire=ttl_seconds,
        )
    return is_available, installed_sha, latest_sha, error


def resolve_asset_names(system: str, machine: str) -> tuple[str, str, str]:
    """Maps OS/architecture to (libmpv_remote_name, qjs_remote_name, qjs_local_name)."""
    norm_sys = system.strip().lower()
    norm_arch = machine.strip().lower()
    if norm_arch in ("amd64", "x86_64"):
        norm_arch = "x86_64"
    elif norm_arch in ("aarch64", "arm64"):
        norm_arch = "arm64"

    assets = _ASSET_MAP.get((norm_sys, norm_arch))
    if assets is None:
        raise ValueError(f"Unsupported platform: {system}/{machine}")
    return assets


def _download_to_temp(url: str, dest_dir: Path, prefix: str) -> Path:
    """Downloads url into a temp file in dest_dir, ensuring non-empty content."""
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest_dir, prefix=prefix, delete=False) as tmp_file:
            tmp_path = Path(tmp_file.name)
            total_bytes = 0
            with urllib.request.urlopen(req, timeout=30) as response:
                while chunk := response.read(65536):
                    total_bytes += len(chunk)
                    tmp_file.write(chunk)
        if total_bytes == 0:
            raise ValueError(f"Downloaded empty asset from {url}")
        return tmp_path
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def sync_official_assets() -> tuple[bool, str]:
    """Downloads official libmpv and qjs assets atomically into libs_dir and bin_dir."""
    sys_name = platform.system()
    machine = platform.machine()
    try:
        libmpv_remote, qjs_remote, qjs_local = resolve_asset_names(sys_name, machine)
    except ValueError as e:
        return False, str(e)

    libs_dir = get_libs_dir()
    bin_dir = get_bin_dir()
    libmpv_local = _LOCAL_LIBMPV_NAMES[sys_name.strip().lower()]

    tmp_lib: Path | None = None
    tmp_qjs: Path | None = None
    try:
        tmp_lib = _download_to_temp(
            f"{_RELEASE_DOWNLOAD_BASE}/{libmpv_remote}",
            libs_dir,
            ".libmpv-",
        )
        tmp_qjs = _download_to_temp(
            f"{_RELEASE_DOWNLOAD_BASE}/{qjs_remote}",
            bin_dir,
            ".qjs-",
        )

        target_lib = libs_dir / libmpv_local
        target_qjs = bin_dir / qjs_local
        tmp_lib.replace(target_lib)
        tmp_lib = None
        tmp_qjs.replace(target_qjs)
        tmp_qjs = None

        if os.name != "nt":
            target_qjs.chmod(0o755)

        return True, "✓ Official libmpv and qjs assets synced successfully."
    except Exception as e:
        for leftover in (tmp_lib, tmp_qjs):
            if leftover is not None and leftover.exists():
                leftover.unlink(missing_ok=True)
        return False, f"Failed to sync official assets: {e}"


def perform_update() -> tuple[bool, str]:
    """Upgrades the muplayer package to the latest version from GitHub using uv.

    Returns:
        (success, detail_message)
    """
    uv_executable = shutil.which("uv")
    if not uv_executable:
        return False, "Error: 'uv' executable not found in PATH."

    git_url = f"git+https://github.com/{__github_repo__}.git"
    command = [uv_executable, "tool", "install", git_url, "--reinstall"]

    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as e:
        return False, f"Update failed using uv. Please run 'uv tool install {git_url} --reinstall' manually. ({e})"

    sync_ok, sync_msg = sync_official_assets()
    if not sync_ok:
        return False, f"MuPlayer package updated, but asset sync failed: {sync_msg}"

    return True, f"✓ MuPlayer updated successfully via uv!\n{sync_msg}"
