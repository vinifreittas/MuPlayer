from pathlib import Path
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from muplayer.infrastructure.system.package_uninstaller import (
    get_uninstall_targets,
    perform_uninstall,
    uninstall_uv_tool,
)
from muplayer.main import cli


def _seed_app_dirs(tmp_path: Path) -> dict[str, Path]:
    data_dir = tmp_path / "share" / "MuPlayer"
    bin_dir = data_dir / "bin"
    libs_dir = data_dir / "libs"
    cache_dir = tmp_path / "cache" / "MuPlayer"
    log_dir = tmp_path / "state" / "MuPlayer" / "logs"

    for d in (bin_dir, libs_dir, cache_dir, log_dir):
        d.mkdir(parents=True, exist_ok=True)

    (data_dir / "app_data.db").write_text("db")
    (data_dir / "config.json").write_text("{}")
    (bin_dir / "qjs").write_text("bin")
    (libs_dir / "libmpv.so.2").write_text("lib")
    (cache_dir / "search.db").write_text("cache")
    (log_dir / "muplayer.log").write_text("log")

    return {
        "data": data_dir,
        "bin": bin_dir,
        "libs": libs_dir,
        "cache": cache_dir,
        "log": log_dir,
    }


def _patch_paths(dirs: dict[str, Path]):
    return patch.multiple(
        "muplayer.infrastructure.system.package_uninstaller",
        get_data_dir=MagicMock(return_value=dirs["data"]),
        get_bin_dir=MagicMock(return_value=dirs["bin"]),
        get_libs_dir=MagicMock(return_value=dirs["libs"]),
        get_cache_dir=MagicMock(return_value=dirs["cache"]),
        get_log_dir=MagicMock(return_value=dirs["log"]),
    )


def _patch_cli_paths(dirs: dict[str, Path]):
    return patch.multiple(
        "muplayer.interface.cli.commands.uninstall",
        get_data_dir=MagicMock(return_value=dirs["data"]),
        get_bin_dir=MagicMock(return_value=dirs["bin"]),
        get_libs_dir=MagicMock(return_value=dirs["libs"]),
        get_cache_dir=MagicMock(return_value=dirs["cache"]),
        get_log_dir=MagicMock(return_value=dirs["log"]),
    )


def test_keep_data_uninstall_preserves_db_config_and_logs(tmp_path):
    dirs = _seed_app_dirs(tmp_path)
    with (
        _patch_paths(dirs),
        patch("muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool", return_value=(True, "ok")),
    ):
        to_remove, to_keep = get_uninstall_targets(full_clean=False)
        assert set(to_remove) == {dirs["bin"], dirs["libs"], dirs["cache"]}
        assert set(to_keep) == {dirs["data"] / "app_data.db", dirs["data"] / "config.json", dirs["log"]}

        result = perform_uninstall(full_clean=False)
        assert not result.errors
        assert not dirs["bin"].exists()
        assert not dirs["libs"].exists()
        assert not dirs["cache"].exists()
        assert (dirs["data"] / "app_data.db").exists()
        assert (dirs["data"] / "config.json").exists()
        assert (dirs["log"] / "muplayer.log").exists()


def test_full_clean_uninstall_removes_all_data_and_empty_parent(tmp_path):
    dirs = _seed_app_dirs(tmp_path)
    with (
        _patch_paths(dirs),
        patch("muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool", return_value=(True, "ok")),
    ):
        to_remove, to_keep = get_uninstall_targets(full_clean=True)
        assert set(to_remove) == {dirs["cache"], dirs["log"], dirs["data"]}
        assert to_keep == []

        result = perform_uninstall(full_clean=True)
        assert not result.errors
        assert not dirs["data"].exists()
        assert not dirs["cache"].exists()
        assert not dirs["log"].exists()
        assert not dirs["log"].parent.exists()


def test_uninstall_uv_tool_handles_not_installed():
    proc = MagicMock(returncode=1, stdout="", stderr="Tool `muplayer` is not installed")
    with (
        patch("shutil.which", return_value="/usr/bin/uv"),
        patch("subprocess.run", return_value=proc),
    ):
        ok, msg = uninstall_uv_tool()
    assert ok is True
    assert "not installed" in msg


def test_cli_uninstall_keep_data_and_full_flags(tmp_path):
    runner = CliRunner()

    # Conflicting flags
    res_conflict = runner.invoke(cli, ["uninstall", "--keep-data", "--full"])
    assert res_conflict.exit_code == 1
    assert "Cannot use --keep-data and --full/--purge together" in res_conflict.output

    # --keep-data --yes
    dirs = _seed_app_dirs(tmp_path / "case1")
    with (
        _patch_paths(dirs),
        _patch_cli_paths(dirs),
        patch(
            "muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool",
            return_value=(True, "Removed via uv"),
        ),
    ):
        res_keep = runner.invoke(cli, ["uninstall", "--keep-data", "--yes"])
        assert res_keep.exit_code == 0
        assert (dirs["data"] / "app_data.db").exists()
        assert not dirs["bin"].exists()

    # --full --yes
    dirs_full = _seed_app_dirs(tmp_path / "case2")
    with (
        _patch_paths(dirs_full),
        _patch_cli_paths(dirs_full),
        patch(
            "muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool",
            return_value=(True, "Removed via uv"),
        ),
    ):
        res_full = runner.invoke(cli, ["uninstall", "--full", "--yes"])
        assert res_full.exit_code == 0
        assert not dirs_full["data"].exists()
        assert not dirs_full["cache"].exists()
        assert not dirs_full["log"].exists()


def test_cli_uninstall_interactive_menu(tmp_path):
    runner = CliRunner()

    # Option 3: Cancel
    dirs_cancel = _seed_app_dirs(tmp_path / "cancel")
    with _patch_paths(dirs_cancel), _patch_cli_paths(dirs_cancel):
        res_cancel = runner.invoke(cli, ["uninstall"], input="3\n")
        assert res_cancel.exit_code == 0
        assert "MuPlayer Uninstaller" in res_cancel.output
        assert "Uninstall Options:" in res_cancel.output
        assert dirs_cancel["bin"].exists()

    # Option 1: Keep data
    dirs_keep = _seed_app_dirs(tmp_path / "keep")
    with (
        _patch_paths(dirs_keep),
        _patch_cli_paths(dirs_keep),
        patch(
            "muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool",
            return_value=(True, "Removed via uv"),
        ),
    ):
        res_keep = runner.invoke(cli, ["uninstall"], input="1\n")
        assert res_keep.exit_code == 0
        assert not dirs_keep["bin"].exists()
        assert (dirs_keep["data"] / "app_data.db").exists()

    # Option 2: Full uninstall + confirmation
    dirs_full = _seed_app_dirs(tmp_path / "full")
    with (
        _patch_paths(dirs_full),
        _patch_cli_paths(dirs_full),
        patch(
            "muplayer.infrastructure.system.package_uninstaller.uninstall_uv_tool",
            return_value=(True, "Removed via uv"),
        ),
    ):
        res_full = runner.invoke(cli, ["uninstall"], input="2\ny\n")
        assert res_full.exit_code == 0
        assert not dirs_full["data"].exists()
        assert not dirs_full["cache"].exists()
        assert not dirs_full["log"].exists()
