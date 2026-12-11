import contextlib
import ctypes
import importlib.metadata
import shutil
import subprocess
import sys

from muplayer.infrastructure.system.paths import get_bin_dir, get_libs_dir


def get_version() -> str:
    """Dynamically fetches the installed package version."""
    try:
        return importlib.metadata.version("muplayer")
    except importlib.metadata.PackageNotFoundError:
        return "0.0.1 (local/dev)"


def get_local_libmpv_path() -> str | None:
    """Resolves the repo-managed libmpv shared library inside get_libs_dir()."""
    libs_dir = get_libs_dir()
    for pattern in ("*mpv*.dll", "*mpv*.so*", "*mpv*.dylib"):
        matches = sorted(libs_dir.glob(pattern))
        if matches:
            return str(matches[0])
    return None


def get_local_js_runtime() -> dict[str, dict[str, str]] | None:
    """Resolves the repo-managed qjs binary inside get_bin_dir()."""
    bin_dir = get_bin_dir()
    for candidate in ("qjs", "qjs.exe"):
        path = bin_dir / candidate
        if path.is_file():
            return {"quickjs": {"path": str(path)}}
    return None


def get_libmpv_version(lib_path: str) -> str | None:
    """Reads the libmpv version string via python-mpv after preloading lib_path."""
    player = None
    try:
        ctypes.CDLL(lib_path)
        import mpv

        player = mpv.MPV(video=False)
        version = getattr(player, "mpv_version", None)
        return str(version) if version else None
    except Exception:
        return None
    finally:
        if player is not None:
            with contextlib.suppress(Exception):
                player.terminate()


def get_qjs_version(qjs_path: str) -> str | None:
    """Reads the QuickJS version string by executing qjs --version."""
    try:
        res = subprocess.run(
            [qjs_path, "--version"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        output = (res.stdout or res.stderr or "").strip()
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        return lines[0] if lines else None
    except Exception:
        return None


def check_terminal_support() -> tuple[bool, str | None]:
    """Checks if the terminal environment supports running the Textual TUI."""
    from rich.console import Console

    console = Console()

    if not sys.stdin.isatty():
        return False, "Standard input (stdin) is not attached to an interactive terminal (TTY)."

    if not console.is_terminal:
        return False, "Standard output (stdout) is not attached to an interactive terminal (TTY)."

    if console.is_dumb_terminal:
        return False, "Terminal is identified as 'dumb' and lacks ANSI escape sequence support."

    if console.color_system is None:
        return False, "Terminal environment does not support color rendering."

    return True, None


def get_terminal_dimensions() -> tuple[int, int]:
    """Returns current terminal dimensions as (columns, lines)."""
    cols, lines = shutil.get_terminal_size()
    return cols, lines
