from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from muplayer.infrastructure.system import (
    get_bin_dir,
    get_libmpv_version,
    get_libs_dir,
    get_local_js_runtime,
    get_local_libmpv_path,
    get_qjs_version,
)


def test_paths_resolution():
    """Validates that the new binary and library directories are valid Paths."""
    bin_dir = get_bin_dir()
    libs_dir = get_libs_dir()

    assert bin_dir.name == "bin"
    assert libs_dir.name == "libs"
    assert bin_dir.exists()
    assert libs_dir.exists()


def test_get_local_libmpv_path_finds_repo_lib(tmp_path):
    """Validates that get_local_libmpv_path detects libmpv in get_libs_dir()."""
    with patch("muplayer.infrastructure.system.environment_detector.get_libs_dir", return_value=tmp_path):
        fake_lib = tmp_path / "libmpv.so.2"
        fake_lib.touch()

        assert get_local_libmpv_path() == str(fake_lib)


def test_get_local_libmpv_path_returns_none_when_empty(tmp_path):
    """Validates that get_local_libmpv_path returns None when get_libs_dir() has no libmpv."""
    with patch("muplayer.infrastructure.system.environment_detector.get_libs_dir", return_value=tmp_path):
        assert get_local_libmpv_path() is None


def test_get_local_js_runtime_finds_repo_qjs(tmp_path):
    """Validates that get_local_js_runtime detects qjs in get_bin_dir()."""
    with patch("muplayer.infrastructure.system.environment_detector.get_bin_dir", return_value=tmp_path):
        fake_qjs = tmp_path / "qjs"
        fake_qjs.touch()

        runtime = get_local_js_runtime()
        assert runtime == {"quickjs": {"path": str(fake_qjs)}}


def test_get_local_js_runtime_ignores_system_path_when_empty(tmp_path):
    """Validates that get_local_js_runtime ignores system PATH binaries when get_bin_dir() is empty."""
    with (
        patch("muplayer.infrastructure.system.environment_detector.get_bin_dir", return_value=tmp_path),
        patch("shutil.which", return_value="/usr/bin/node"),
    ):
        assert get_local_js_runtime() is None


def test_get_libmpv_version_reads_mpv_version_and_terminates():
    """Validates that get_libmpv_version preloads lib_path, reads mpv_version, and terminates."""
    mock_player = MagicMock()
    mock_player.mpv_version = "mpv 0.39.0"
    mock_mpv_cls = MagicMock(return_value=mock_player)

    with (
        patch("muplayer.infrastructure.system.environment_detector.ctypes.CDLL") as mock_cdll,
        patch.dict("sys.modules", {"mpv": SimpleNamespace(MPV=mock_mpv_cls)}),
    ):
        version = get_libmpv_version("/fake/libs/libmpv.so.2")

    assert version == "mpv 0.39.0"
    mock_cdll.assert_called_once_with("/fake/libs/libmpv.so.2")
    mock_mpv_cls.assert_called_once_with(video=False)
    mock_player.terminate.assert_called_once()


def test_get_libmpv_version_returns_none_on_error():
    """Validates that get_libmpv_version returns None if loading libmpv fails."""
    with patch("muplayer.infrastructure.system.environment_detector.ctypes.CDLL", side_effect=OSError("bad lib")):
        assert get_libmpv_version("/fake/libs/libmpv.so.2") is None


def test_get_qjs_version_parses_first_line():
    """Validates that get_qjs_version returns the first non-empty line from qjs --version."""
    with patch(
        "muplayer.infrastructure.system.environment_detector.subprocess.run",
        return_value=SimpleNamespace(returncode=0, stdout="QuickJS version 2025-04-26\nCopyright...\n"),
    ) as mock_run:
        version = get_qjs_version("/fake/bin/qjs")

    assert version == "QuickJS version 2025-04-26"
    mock_run.assert_called_once()


def test_get_qjs_version_returns_none_on_failure():
    """Validates that get_qjs_version returns None if executing qjs fails."""
    with patch(
        "muplayer.infrastructure.system.environment_detector.subprocess.run",
        side_effect=OSError("missing"),
    ):
        assert get_qjs_version("/fake/bin/qjs") is None


def test_setup_command_removed():
    """Validates that the legacy 'setup' subcommand is no longer registered."""
    from muplayer.main import cli

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "setup" not in result.output
