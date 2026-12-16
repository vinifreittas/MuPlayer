from unittest.mock import AsyncMock, MagicMock, patch

import diskcache
import pytest
from textual.app import App, ComposeResult
from textual.widgets import Switch

from muplayer.application.playback_service import PlaybackService
from muplayer.domain.config import AppConfig
from muplayer.infrastructure.system.package_updater import check_for_updates_cached
from muplayer.interface.tui.app import MuPlayer
from muplayer.interface.tui.modals.configurations.configurations import Configurations


def test_app_config_check_updates_defaults_to_true():
    config = AppConfig()
    assert config.check_updates is True

    disabled = AppConfig(check_updates=False)
    assert disabled.check_updates is False


def test_check_for_updates_cached_stores_and_reuses_result(tmp_path):
    cache = diskcache.Cache(str(tmp_path / "cache"))
    try:
        with (
            patch(
                "muplayer.infrastructure.system.package_updater.check_for_updates",
                return_value=(True, "aaa1111", "bbb2222", None),
            ) as mock_check,
            patch(
                "muplayer.infrastructure.system.package_updater.get_installed_commit_sha",
                return_value="aaa1111",
            ),
        ):
            first = check_for_updates_cached(cache=cache)
            second = check_for_updates_cached(cache=cache)

        assert first == (True, "aaa1111", "bbb2222", None)
        assert second == (True, "aaa1111", "bbb2222", None)
        mock_check.assert_called_once()
    finally:
        cache.close()


def test_check_for_updates_cached_rechecks_when_installed_sha_changes(tmp_path):
    cache = diskcache.Cache(str(tmp_path / "cache"))
    try:
        with (
            patch(
                "muplayer.infrastructure.system.package_updater.check_for_updates",
                side_effect=[
                    (True, "aaa1111", "bbb2222", None),
                    (False, "bbb2222", "bbb2222", None),
                ],
            ) as mock_check,
            patch(
                "muplayer.infrastructure.system.package_updater.get_installed_commit_sha",
                return_value="bbb2222",
            ),
        ):
            first = check_for_updates_cached(cache=cache)
            second = check_for_updates_cached(cache=cache)

        assert first == (True, "aaa1111", "bbb2222", None)
        assert second == (False, "bbb2222", "bbb2222", None)
        assert mock_check.call_count == 2
    finally:
        cache.close()


def test_check_for_updates_cached_does_not_cache_errors(tmp_path):
    cache = diskcache.Cache(str(tmp_path / "cache"))
    try:
        with patch(
            "muplayer.infrastructure.system.package_updater.check_for_updates",
            side_effect=[
                (False, "aaa1111", None, "Network error"),
                (True, "aaa1111", "bbb2222", None),
            ],
        ) as mock_check:
            first = check_for_updates_cached(cache=cache)
            second = check_for_updates_cached(cache=cache)

        assert first == (False, "aaa1111", None, "Network error")
        assert second == (True, "aaa1111", "bbb2222", None)
        assert mock_check.call_count == 2
    finally:
        cache.close()


class _ModalHostApp(App[None]):
    def compose(self) -> ComposeResult:
        yield from ()


def _make_muplayer(check_updates: bool = True, cache=None) -> MuPlayer:
    audio = MagicMock()
    audio.is_paused = True
    audio.set_volume.return_value = 50
    playback = PlaybackService(audio_player=audio, media_provider=MagicMock())

    library = MagicMock()
    library.get_playlists = AsyncMock(return_value=[])

    search = MagicMock()

    config_service = MagicMock()
    config_service.config = AppConfig(check_updates=check_updates, theme="textual-dark", language="en")

    return MuPlayer(
        playback_service=playback,
        library_service=library,
        search_service=search,
        config_service=config_service,
        cache=cache,
    )


@pytest.mark.asyncio
async def test_configurations_modal_includes_check_updates_toggle():
    config = AppConfig(check_updates=True)
    app = _ModalHostApp()
    async with app.run_test() as pilot:
        modal = Configurations(config=config)
        dismiss_result = None

        def on_dismiss(result):
            nonlocal dismiss_result
            dismiss_result = result

        app.push_screen(modal, on_dismiss)
        await pilot.pause()

        toggle = modal.query_one("#config-check-updates", Switch)
        assert toggle.value is True

        toggle.value = False
        modal.action_dismiss()
        await pilot.pause()

        assert dismiss_result is not None
        assert dismiss_result["check_updates"] is False


@pytest.mark.asyncio
async def test_muplayer_notifies_when_update_available_on_startup():
    app = _make_muplayer(check_updates=True)
    with (
        patch(
            "muplayer.interface.tui.app.check_for_updates_cached",
            return_value=(True, "aaa1111", "bbb2222", None),
        ) as mock_check,
        patch.object(app, "notify") as mock_notify,
    ):
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

    mock_check.assert_called_once()
    mock_notify.assert_called_once()
    message = mock_notify.call_args.args[0]
    assert "bbb2222" in message
    assert "muplayer update" in message


@pytest.mark.asyncio
async def test_muplayer_skips_update_check_when_disabled():
    app = _make_muplayer(check_updates=False)
    with patch("muplayer.interface.tui.app.check_for_updates_cached") as mock_check:
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

    mock_check.assert_not_called()


@pytest.mark.asyncio
async def test_muplayer_suppresses_update_check_errors_silently():
    app = _make_muplayer(check_updates=True)
    with (
        patch(
            "muplayer.interface.tui.app.check_for_updates_cached",
            return_value=(False, None, None, "Network error"),
        ) as mock_check,
        patch.object(app, "notify") as mock_notify,
    ):
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

    mock_check.assert_called_once()
    mock_notify.assert_not_called()
