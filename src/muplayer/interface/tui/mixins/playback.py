from __future__ import annotations

import contextlib
import logging
import threading
from typing import TYPE_CHECKING, Any

from textual import on, work
from textual.css.query import NoMatches
from textual.message import Message
from textual.message_pump import MessagePump

from muplayer.domain import Song
from muplayer.infrastructure.i18n import t
from muplayer.interface.tui.mixins.base import safe_call_from_thread
from muplayer.interface.tui.modals import QueueModal
from muplayer.interface.tui.views import SearchView
from muplayer.interface.tui.widgets import MiniPlayer, SongList

if TYPE_CHECKING:
    from muplayer.application.config_service import ConfigService
    from muplayer.application.playback_service import PlaybackService

logger = logging.getLogger(__name__)


class PlaybackMixin(MessagePump):
    """Mixin responsible for audio playback control, progress updates, and MiniPlayer events."""

    playback_service: PlaybackService
    config_service: ConfigService
    is_playing: bool
    current_time: int
    is_shuffling: bool
    is_repeating: bool
    update_timer: Any

    class TrackStarted(Message):
        def __init__(self, song: Song):
            super().__init__()
            self.song = song

    def _play_track(self, index: int) -> None:
        """Selects track in service and triggers background worker for audio."""
        logger.debug("_play_track(%d): called.", index)
        # 1. The service pauses the player and updates its internal state (is_playing, is_loading).
        song = self.playback_service.select_track(index)
        if not song:
            logger.debug("_play_track(%d): select_track returned None, aborting.", index)
            return

        logger.debug("_play_track(%d): '%s' selected. Syncing UI reactives without watcher.", index, song.title)
        # 2. Synchronize UI reactives without triggering the watcher (which would call pause() again).
        #    Textual stores the reactive's internal value in _reactive_{name}.
        self._reactive_is_playing = False  # type: ignore[attr-defined]
        self._reactive_current_time = 0  # type: ignore[attr-defined]
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).is_playing = False
            self.query_one(MiniPlayer).current_song = song
            self.query_one(MiniPlayer).time_elapsed = 0

        # 3. Cancel any in-flight pre-playback worker and issue a fresh token for the new one.
        if hasattr(self, "_cancel_event"):
            self._cancel_event.set()
        self._cancel_event = threading.Event()

        logger.debug("_play_track(%d): starting audio worker.", index)
        self._start_audio_worker(self._cancel_event)

    @work(thread=True, exclusive=True)
    def _start_audio_worker(self, cancel: threading.Event) -> None:
        """Background thread worker for media loading and playback engine ignition."""
        logger.debug("Worker: started.")
        try:
            result = self.playback_service.prepare_and_play_active_song(cancel=cancel)
            if result is None:
                logger.debug("Worker: superseded by a newer track selection, exiting silently.")
                return
            logger.debug("Worker: prepare_and_play succeeded. Scheduling is_playing=True on UI thread.")
            safe_call_from_thread(self, setattr, self, "is_playing", True)
            active_song = self.playback_service.active_song
            if active_song:
                safe_call_from_thread(self, self.post_message, PlaybackMixin.TrackStarted(active_song))
        except ValueError:
            logger.debug("Worker: ValueError (missing URL). Scheduling is_playing=False on UI thread.")
            safe_call_from_thread(self, self.notify, t("playback_missing_url"), severity="error")
            safe_call_from_thread(self, setattr, self, "is_playing", False)
        except Exception as e:
            logger.error("Playback failed: %s", e, exc_info=True)
            logger.debug("Worker: Exception caught. Scheduling is_playing=False on UI thread.")
            safe_call_from_thread(self, self.notify, t("playback_engine_error"), severity="error")
            safe_call_from_thread(self, setattr, self, "is_playing", False)

    # --------------------------------------------------------------------------
    # REACTIVE WATCHERS
    # --------------------------------------------------------------------------

    def watch_is_playing(self, is_playing: bool) -> None:
        logger.debug(
            "watch_is_playing fired: is_playing=%s. player.is_paused=%s, service._is_loading=%s",
            is_playing,
            self.playback_service.is_paused,
            self.playback_service.is_loading,
        )
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).is_playing = is_playing

        if is_playing:
            self.playback_service.play()
        else:
            self.playback_service.pause()

        if self.update_timer:
            if is_playing:
                self.update_timer.resume()
            else:
                self.update_timer.pause()

    def watch_current_time(self, seconds: int) -> None:
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).time_elapsed = seconds

    def watch_is_shuffling(self, is_shuffling: bool) -> None:
        self.playback_service.is_shuffling = is_shuffling
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).is_shuffling = is_shuffling

    def watch_is_repeating(self, is_repeating: bool) -> None:
        self.playback_service.is_repeating = is_repeating
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).is_repeating = is_repeating

    # --------------------------------------------------------------------------
    # KEYBINDING ACTIONS
    # --------------------------------------------------------------------------

    def action_toggle_play(self) -> None:
        # Ignore the key while the song is being extracted or loaded.
        if getattr(self.playback_service, "is_loading", False):
            return

        self.is_playing = self.playback_service.toggle_play()

    def action_volume_up(self) -> None:
        new_vol = self.playback_service.adjust_volume(+5)
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).volume = new_vol
        self.config_service.update_volume(new_vol)

    def action_volume_down(self) -> None:
        new_vol = self.playback_service.adjust_volume(-5)
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).volume = new_vol
        self.config_service.update_volume(new_vol)

    def action_next_track(self) -> None:
        self._handle_next_track()

    def action_prev_track(self) -> None:
        self._handle_prev_track()

    def action_toggle_shuffle(self) -> None:
        self.is_shuffling = not self.is_shuffling

    def action_toggle_repeat(self) -> None:
        self.is_repeating = not self.is_repeating

    def action_open_queue(self) -> None:
        if isinstance(getattr(self, "screen", None), QueueModal):
            self.screen.dismiss()
            return
        self.push_screen(QueueModal(self.playback_service.current_queue, self.playback_service.current_index))

    def action_play_next(self) -> None:
        target_song = self._resolve_target_song()  # type: ignore[attr-defined]
        if not target_song:
            self.notify(t("queue_no_song_selected"), severity="warning")
            return
        idx, should_start = self.playback_service.play_next(target_song)
        if should_start:
            self._play_track(idx)
        else:
            self.notify(t("queue_added_next").format(title=target_song.title), severity="information")
        self._refresh_open_queue_modal()

    def action_add_to_queue(self) -> None:
        target_song = self._resolve_target_song()  # type: ignore[attr-defined]
        if not target_song:
            self.notify(t("queue_no_song_selected"), severity="warning")
            return
        idx, should_start = self.playback_service.add_to_queue(target_song)
        if should_start:
            self._play_track(idx)
        else:
            self.notify(t("queue_added_end").format(title=target_song.title), severity="information")
        self._refresh_open_queue_modal()

    def _refresh_open_queue_modal(self, *, focus_index: int | None = None) -> None:
        screen = getattr(self, "screen", None)
        if isinstance(screen, QueueModal):
            screen.refresh_queue(
                self.playback_service.current_queue,
                self.playback_service.current_index,
                focus_index=focus_index,
            )

    def _update_playback_progress(self) -> None:
        current_time, should_advance = self.playback_service.update_progress()
        self.current_time = current_time

        if should_advance:
            self.is_playing = False
            self._handle_next_track()

    # --------------------------------------------------------------------------
    # UI EVENT HANDLERS
    # --------------------------------------------------------------------------

    @on(MiniPlayer.TogglePlay)
    def _handle_miniplayer_toggle(self) -> None:
        self.action_toggle_play()

    @on(MiniPlayer.ToggleShuffle)
    def _handle_toggle_shuffle(self) -> None:
        self.action_toggle_shuffle()

    @on(MiniPlayer.ToggleRepeat)
    def _handle_toggle_repeat(self) -> None:
        self.action_toggle_repeat()

    @on(SearchView.SongSelected)
    @on(SongList.SongSelected)
    def _handle_song_selection(self, event: SearchView.SongSelected | SongList.SongSelected) -> None:
        songs = event.context_songs if isinstance(event, SongList.SongSelected) and event.is_playlist else [event.song]
        idx = self.playback_service.set_queue(songs, start_song=event.song)
        self._play_track(idx)

    @on(SongList.PlayAll)
    def _handle_play_all(self, event: SongList.PlayAll) -> None:
        if event.context_songs:
            idx = self.playback_service.set_queue(event.context_songs)
            self._play_track(idx)

    @on(MiniPlayer.NextTrack)
    def _handle_next_track(self) -> None:
        next_idx = self.playback_service.get_next_index()
        if next_idx is None:
            self.is_playing = False
            self.notify(t("queue_ended"), severity="information")
            return
        self._play_track(next_idx)

    @on(MiniPlayer.PrevTrack)
    def _handle_prev_track(self) -> None:
        prev_idx = self.playback_service.get_prev_index()
        self._play_track(prev_idx)

    @on(MiniPlayer.OpenQueue)
    def _handle_open_queue(self) -> None:
        self.action_open_queue()

    @on(TrackStarted)
    def _handle_track_started_queue_sync(self) -> None:
        self._refresh_open_queue_modal()

    @on(QueueModal.JumpToTrack)
    def _handle_queue_jump(self, event: QueueModal.JumpToTrack) -> None:
        self._play_track(event.index)
        self._refresh_open_queue_modal(focus_index=event.index)

    @on(QueueModal.MoveTrack)
    def _handle_queue_move(self, event: QueueModal.MoveTrack) -> None:
        if self.playback_service.move_queue_item(event.from_index, event.to_index):
            self._refresh_open_queue_modal(focus_index=event.to_index)

    @on(QueueModal.RemoveTrack)
    def _handle_queue_remove(self, event: QueueModal.RemoveTrack) -> None:
        active_changed, new_active = self.playback_service.remove_from_queue(event.index)
        if active_changed:
            if new_active is not None:
                self._play_track(self.playback_service.current_index)
            else:
                self.is_playing = False
                self.current_time = 0
                with contextlib.suppress(NoMatches):
                    mini = self.query_one(MiniPlayer)
                    mini.current_song = None
                    mini.is_playing = False
        self._refresh_open_queue_modal(focus_index=event.index)

    @on(QueueModal.ClearQueue)
    def _handle_queue_clear(self) -> None:
        self.playback_service.clear_queue(keep_active=True)
        self._refresh_open_queue_modal()
        self.notify(t("queue_cleared"), severity="information")
