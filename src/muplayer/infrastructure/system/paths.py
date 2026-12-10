"""
Centralized path management for MuPlayer using platformdirs.

This module ensures all application data is stored in OS-standard directories,
making the application completely independent of the Current Working Directory (CWD).

Directories resolved:
- Linux:   ~/.local/share/MuPlayer/, ~/.cache/MuPlayer/, ~/.local/state/MuPlayer/logs/
- macOS:   ~/Library/Application Support/MuPlayer/
- Windows: C:\\Users\\<user>\\AppData\\Local\\vinifreittas\\MuPlayer\\
"""

import contextlib
from pathlib import Path

from platformdirs import user_cache_dir, user_data_dir, user_log_dir

APP_NAME = "MuPlayer"
APP_AUTHOR = "vinifreittas"


def _ensure_dir(path: Path) -> Path:
    with contextlib.suppress(OSError):
        path.mkdir(parents=True, exist_ok=True)
    return path


def get_data_dir(*, create: bool = True) -> Path:
    """Returns the platform-appropriate directory for persistent app data (DB, config)."""
    path = Path(user_data_dir(APP_NAME, APP_AUTHOR))
    return _ensure_dir(path) if create else path


def get_log_dir(*, create: bool = True) -> Path:
    """Returns the platform-appropriate directory for application log files."""
    path = Path(user_log_dir(APP_NAME, APP_AUTHOR))
    return _ensure_dir(path) if create else path


def get_cache_dir(*, create: bool = True) -> Path:
    """Returns the platform-appropriate directory for disk cache storage."""
    path = Path(user_cache_dir(APP_NAME, APP_AUTHOR))
    return _ensure_dir(path) if create else path


def get_bin_dir(*, create: bool = True) -> Path:
    """Returns the platform-appropriate directory for user executable binaries."""
    path = get_data_dir(create=create) / "bin"
    return _ensure_dir(path) if create else path


def get_libs_dir(*, create: bool = True) -> Path:
    """Returns the platform-appropriate directory for user shared libraries."""
    path = get_data_dir(create=create) / "libs"
    return _ensure_dir(path) if create else path
