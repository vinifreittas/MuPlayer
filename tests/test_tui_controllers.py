from unittest.mock import AsyncMock, MagicMock

import pytest
from textual.app import App, ComposeResult

from muplayer.application.playback_service import PlaybackService
from muplayer.domain import Song
from muplayer.domain.config import AppConfig
from muplayer.interface.tui.app import MuPlayer
from muplayer.interface.tui.mixins.base import safe_call_from_thread
from muplayer.interface.tui.modals import QueueModal
from muplayer.interface.tui.widgets import MiniPlayer


def test_safe_call_from_thread_when_running():
    target = MagicMock()
    target.is_running = True
    func = MagicMock()

    safe_call_from_thread(target, func, "arg1", kw="kw1")

    target.call_from_thread.assert_called_once_with(func, "arg1", kw="kw1")


def test_safe_call_from_thread_when_not_running():
    target = MagicMock()
    target.is_running = False
    func = MagicMock()

    safe_call_from_thread(target, func, "arg1")

    target.call_from_thread.assert_not_called()


def test_safe_call_from_thread_suppresses_runtime_error():
    target = MagicMock()
    target.is_running = True
    target.call_from_thread.side_effect = RuntimeError("App is not running")
    func = MagicMock()

    # Should not raise exception
    safe_call_from_thread(target, func, "arg1")
    target.call_from_thread.assert_called_once_with(func, "arg1")


@pytest.mark.asyncio
async def test_miniplayer_queue_button_posts_open_queue():
    received: list[MiniPlayer.OpenQueue] = []

    class _TestApp(App[None]):
        def compose(self) -> ComposeResult:
            yield MiniPlayer()

        def on_mini_player_open_queue(self, message: MiniPlayer.OpenQueue) -> None:
            received.append(message)

    app = _TestApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.click("#queue-btn")
        assert len(received) == 1


def _make_muplayer_for_queue_tests() -> MuPlayer:
    audio = MagicMock()
    audio.is_paused = True
    audio.set_volume.return_value = 50
    playback = PlaybackService(audio_player=audio, media_provider=MagicMock())

    library = MagicMock()
    library.get_playlists = AsyncMock(return_value=[])
    library.get_history = AsyncMock(return_value=[])

    search = MagicMock()
    config = MagicMock()
    config.config = AppConfig(volume=50, language="en", search_limit=15)

    return MuPlayer(
        playback_service=playback,
        library_service=library,
        search_service=search,
        config_service=config,
    )


@pytest.mark.asyncio
async def test_action_play_next_and_add_to_queue():
    app = _make_muplayer_for_queue_tests()
    s1 = Song(title="Song 1", artist="Artist 1", duration=100, source="u1")
    s2 = Song(title="Song 2", artist="Artist 2", duration=100, source="u2")
    s3 = Song(title="Song 3", artist="Artist 3", duration=100, source="u3")

    app._play_track = MagicMock()
    app.notify = MagicMock()

    async with app.run_test(size=(80, 24)):
        # Empty queue: play_next starts playback at index 0
        app._resolve_target_song = MagicMock(return_value=s1)
        app.action_play_next()
        assert app.playback_service.current_queue == [s1]
        app._play_track.assert_called_once_with(0)

        # Non-empty queue: add_to_queue appends, play_next inserts right after active
        app._play_track.reset_mock()
        app._resolve_target_song = MagicMock(return_value=s3)
        app.action_add_to_queue()
        app._resolve_target_song = MagicMock(return_value=s2)
        app.action_play_next()

        assert app.playback_service.current_queue == [s1, s2, s3]
        app._play_track.assert_not_called()
        assert app.notify.call_count == 2


@pytest.mark.asyncio
async def test_queue_modal_actions_update_service_and_refresh():
    app = _make_muplayer_for_queue_tests()
    s1 = Song(title="Song 1", artist="Artist 1", duration=100, source="u1")
    s2 = Song(title="Song 2", artist="Artist 2", duration=100, source="u2")
    s3 = Song(title="Song 3", artist="Artist 3", duration=100, source="u3")
    app.playback_service.set_queue([s1, s2, s3], start_song=s1)
    app.playback_service.select_track(0)
    app._play_track = MagicMock()

    async with app.run_test(size=(80, 24)) as pilot:
        app.action_open_queue()
        await pilot.pause()

        assert isinstance(app.screen, QueueModal)
        modal = app.screen
        assert modal.styles.background.a == 0

        # Move s3 (index 2) to index 1
        modal.post_message(QueueModal.MoveTrack(2, 1))
        await pilot.pause()
        assert app.playback_service.current_queue == [s1, s3, s2]

        # Remove active song (index 0) -> triggers _play_track(0) for new active s3
        modal.post_message(QueueModal.RemoveTrack(0))
        await pilot.pause()
        assert app.playback_service.current_queue == [s3, s2]
        app._play_track.assert_called_with(0)

        # Clear upcoming -> keeps only active s3
        modal.post_message(QueueModal.ClearQueue())
        await pilot.pause()
        assert app.playback_service.current_queue == [s3]

        # Remove last remaining song -> resets MiniPlayer
        modal.post_message(QueueModal.RemoveTrack(0))
        await pilot.pause()
        assert app.playback_service.current_queue == []
        assert app.query_one(MiniPlayer).current_song is None


@pytest.mark.asyncio
async def test_search_and_history_select_single_song_while_playlist_queues_all():
    from muplayer.interface.tui.views import SearchView
    from muplayer.interface.tui.widgets import SongList

    app = _make_muplayer_for_queue_tests()
    s1 = Song(title="Song 1", artist="Artist 1", duration=100, source="u1")
    s2 = Song(title="Song 2", artist="Artist 2", duration=100, source="u2")
    s3 = Song(title="Song 3", artist="Artist 3", duration=100, source="u3")
    app._play_track = MagicMock()

    async with app.run_test(size=(80, 24)) as pilot:
        # SearchView selection -> only the selected song enters the queue
        app.post_message(SearchView.SongSelected(s2, [s1, s2, s3]))
        await pilot.pause()
        assert app.playback_service.current_queue == [s2]
        app._play_track.assert_called_with(0)

        # History selection (SongList with playlist_name=None) -> only selected song enters
        app._play_track.reset_mock()
        app.post_message(SongList.SongSelected(s3, [s1, s2, s3], is_playlist=False))
        await pilot.pause()
        assert app.playback_service.current_queue == [s3]
        app._play_track.assert_called_with(0)

        # Playlist selection (is_playlist=True) -> entire playlist enters, starting at s2
        app._play_track.reset_mock()
        app.post_message(SongList.SongSelected(s2, [s1, s2, s3], is_playlist=True))
        await pilot.pause()
        assert app.playback_service.current_queue == [s1, s2, s3]
        app._play_track.assert_called_with(1)
