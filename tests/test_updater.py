from io import BytesIO
from unittest.mock import patch

import pytest

from muplayer.infrastructure.system.package_updater import (
    perform_update,
    resolve_asset_names,
    sync_official_assets,
)


class _FakeResponse(BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Linux", "x86_64", ("libmpv-linux-x86_64.so.2", "qjs-linux-x86_64", "qjs")),
        ("Linux", "aarch64", ("libmpv-linux-arm64.so.2", "qjs-linux-arm64", "qjs")),
        ("Darwin", "arm64", ("libmpv-macos-arm64.dylib", "qjs-macos-arm64", "qjs")),
        ("Darwin", "x86_64", ("libmpv-macos-x86_64.dylib", "qjs-macos-x86_64", "qjs")),
        ("Windows", "AMD64", ("libmpv-windows-x86_64.dll", "qjs-windows-x86_64.exe", "qjs.exe")),
    ],
)
def test_resolve_asset_names_supported_platforms(system, machine, expected):
    assert resolve_asset_names(system, machine) == expected


@pytest.mark.parametrize(
    ("system", "machine"),
    [
        ("Windows", "ARM64"),
        ("FreeBSD", "amd64"),
    ],
)
def test_resolve_asset_names_unsupported_platform_raises(system, machine):
    with pytest.raises(ValueError, match="Unsupported platform"):
        resolve_asset_names(system, machine)


def test_sync_official_assets_installs_atomically(tmp_path):
    libs_dir = tmp_path / "libs"
    bin_dir = tmp_path / "bin"
    libs_dir.mkdir()
    bin_dir.mkdir()

    lib_bytes = b"fake-libmpv-binary"
    qjs_bytes = b"fake-qjs-binary"

    def fake_urlopen(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else req
        if url.endswith("/libmpv-linux-x86_64.so.2"):
            return _FakeResponse(lib_bytes)
        if url.endswith("/qjs-linux-x86_64"):
            return _FakeResponse(qjs_bytes)
        raise AssertionError(f"Unexpected URL: {url}")

    with (
        patch("muplayer.infrastructure.system.package_updater.platform.system", return_value="Linux"),
        patch("muplayer.infrastructure.system.package_updater.platform.machine", return_value="x86_64"),
        patch("muplayer.infrastructure.system.package_updater.get_libs_dir", return_value=libs_dir),
        patch("muplayer.infrastructure.system.package_updater.get_bin_dir", return_value=bin_dir),
        patch("muplayer.infrastructure.system.package_updater.urllib.request.urlopen", side_effect=fake_urlopen),
    ):
        ok, msg = sync_official_assets()

    assert ok is True
    assert "synced" in msg.lower() or "updated" in msg.lower()
    assert (bin_dir / "qjs").read_bytes() == qjs_bytes
    lib_files = list(libs_dir.glob("*mpv*"))
    assert len(lib_files) == 1
    assert lib_files[0].read_bytes() == lib_bytes


def test_sync_official_assets_aborts_on_empty_or_failed_download(tmp_path):
    libs_dir = tmp_path / "libs"
    bin_dir = tmp_path / "bin"
    libs_dir.mkdir()
    bin_dir.mkdir()

    existing_lib = libs_dir / "libmpv.so.2"
    existing_lib.write_bytes(b"original-lib")
    existing_qjs = bin_dir / "qjs"
    existing_qjs.write_bytes(b"original-qjs")

    def fake_urlopen(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else req
        if url.endswith("/libmpv-linux-x86_64.so.2"):
            return _FakeResponse(b"new-lib")
        if url.endswith("/qjs-linux-x86_64"):
            return _FakeResponse(b"")
        raise AssertionError(f"Unexpected URL: {url}")

    with (
        patch("muplayer.infrastructure.system.package_updater.platform.system", return_value="Linux"),
        patch("muplayer.infrastructure.system.package_updater.platform.machine", return_value="x86_64"),
        patch("muplayer.infrastructure.system.package_updater.get_libs_dir", return_value=libs_dir),
        patch("muplayer.infrastructure.system.package_updater.get_bin_dir", return_value=bin_dir),
        patch("muplayer.infrastructure.system.package_updater.urllib.request.urlopen", side_effect=fake_urlopen),
    ):
        ok, msg = sync_official_assets()

    assert ok is False
    assert "empty" in msg.lower()
    assert existing_lib.read_bytes() == b"original-lib"
    assert existing_qjs.read_bytes() == b"original-qjs"
    assert [p.name for p in libs_dir.iterdir()] == ["libmpv.so.2"]
    assert [p.name for p in bin_dir.iterdir()] == ["qjs"]


def test_perform_update_fails_if_asset_sync_fails():
    with (
        patch("muplayer.infrastructure.system.package_updater.shutil.which", return_value="/usr/bin/uv"),
        patch("muplayer.infrastructure.system.package_updater.subprocess.run"),
        patch(
            "muplayer.infrastructure.system.package_updater.sync_official_assets",
            return_value=(False, "Network error downloading assets"),
        ),
    ):
        ok, msg = perform_update()

    assert ok is False
    assert "Network error" in msg
