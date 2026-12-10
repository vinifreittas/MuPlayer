from __future__ import annotations

import contextlib
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from muplayer.infrastructure.system.paths import (
    APP_AUTHOR,
    APP_NAME,
    get_bin_dir,
    get_cache_dir,
    get_data_dir,
    get_libs_dir,
    get_log_dir,
)


@dataclass
class UninstallResult:
    """Summary of what was removed, preserved, or failed during uninstallation."""

    full_clean: bool
    removed_paths: list[Path] = field(default_factory=list)
    kept_paths: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    tool_uninstalled: bool = False
    tool_message: str = ""


def get_uninstall_targets(*, full_clean: bool) -> tuple[list[Path], list[Path]]:
    """Resolve existing paths to remove and preserve based on the uninstall mode.

    Args:
        full_clean: When True, removes all data, config, and logs in addition to
            binaries, shared libraries, and cache. When False, preserves user data
            (database, config.json, logs) and removes only downloaded runtimes/cache.

    Returns:
        Tuple of (paths_to_remove, paths_to_keep).
    """
    data_dir = get_data_dir(create=False)
    bin_dir = get_bin_dir(create=False)
    libs_dir = get_libs_dir(create=False)
    cache_dir = get_cache_dir(create=False)
    log_dir = get_log_dir(create=False)

    if full_clean:
        candidates = [cache_dir, log_dir, data_dir]
        to_remove = [p for p in candidates if p.exists()]
        return to_remove, []

    remove_candidates = [bin_dir, libs_dir, cache_dir]
    to_remove = [p for p in remove_candidates if p.exists()]

    keep_candidates = [
        data_dir / "app_data.db",
        data_dir / "config.json",
        log_dir,
    ]
    to_keep = [p for p in keep_candidates if p.exists()]
    return to_remove, to_keep


def _remove_path(path: Path) -> str | None:
    """Delete a file, symlink, or directory tree, returning an error message on failure."""
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    except OSError as exc:
        return f"Failed to remove {path}: {exc}"
    return None


def _cleanup_empty_app_parents(removed_paths: list[Path]) -> None:
    """Remove empty parent wrapper directories created for MuPlayer (e.g. state/MuPlayer or Windows author dir)."""
    for path in removed_paths:
        parent = path.parent
        if parent.name in {APP_NAME, APP_AUTHOR}:
            with contextlib.suppress(OSError):
                parent.rmdir()


def uninstall_uv_tool(package_name: str = "muplayer") -> tuple[bool, str]:
    """Uninstall the MuPlayer CLI tool via uv if available."""
    uv_executable = shutil.which("uv")
    if not uv_executable:
        return False, "Warning: 'uv' executable not found in PATH; remove the Python package manually."

    command = [uv_executable, "tool", "uninstall", package_name]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        return False, f"Failed to execute uv ({exc}). Run 'uv tool uninstall {package_name}' manually."

    output = f"{proc.stdout}\n{proc.stderr}".strip()
    if proc.returncode == 0:
        return True, f"Uninstalled '{package_name}' via uv."

    lowered = output.lower()
    if "not installed" in lowered or "no tools" in lowered:
        return True, f"'{package_name}' is not installed as a uv tool (skipped)."

    if sys.platform == "win32":
        return (
            False,
            f"Could not remove '{package_name}' while running on Windows. Run 'uv tool uninstall {package_name}' manually.",
        )

    detail = output or f"exit code {proc.returncode}"
    return False, f"Failed to uninstall '{package_name}' via uv ({detail})."


def perform_uninstall(*, full_clean: bool = False, skip_tool: bool = False) -> UninstallResult:
    """Execute MuPlayer uninstallation in keep-data or full-clean mode."""
    to_remove, to_keep = get_uninstall_targets(full_clean=full_clean)
    result = UninstallResult(full_clean=full_clean, kept_paths=to_keep)

    for path in to_remove:
        err = _remove_path(path)
        if err:
            result.errors.append(err)
        else:
            result.removed_paths.append(path)

    if full_clean and result.removed_paths:
        _cleanup_empty_app_parents(result.removed_paths)

    if skip_tool:
        result.tool_uninstalled = True
        result.tool_message = "Skipped uv tool removal."
    else:
        ok, msg = uninstall_uv_tool()
        result.tool_uninstalled = ok
        result.tool_message = msg
        if not ok:
            result.errors.append(msg)

    return result
