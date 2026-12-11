from __future__ import annotations

import contextlib
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Label, ListItem, ListView

from muplayer.domain import Song
from muplayer.infrastructure.i18n import t
from muplayer.interface.tui.helpers import format_time


class _QueueItem(ListItem):
    """Single row inside QueueModal representing a queued track."""

    def __init__(self, index: int, song: Song, *, is_active: bool) -> None:
        classes = "queue-item queue-item-active" if is_active else "queue-item"
        super().__init__(classes=classes)
        self.queue_index = index
        self.song = song
        self.is_active = is_active

    def compose(self) -> ComposeResult:
        marker = "▶" if self.is_active else " "
        text = f"{self.queue_index + 1}. {self.song.title} - {self.song.artist}"
        with Horizontal(classes="queue-item-row"):
            yield Label(marker, classes="queue-item-marker")
            yield Label(text, classes="queue-item-label")
            yield Label(format_time(self.song.duration), classes="queue-item-duration")


class QueueModal(ModalScreen[None]):
    """Modal screen for viewing and manipulating the current playback queue."""

    CSS_PATH = "queue_modal.tcss"

    BINDINGS: ClassVar = [
        Binding("escape", "close_modal", "Close"),
        Binding("delete", "remove_selected", "Remove"),
        Binding("backspace", "remove_selected", "Remove", show=False),
        Binding("u", "move_up", "Move Up"),
        Binding("shift+up", "move_up", "Move Up", show=False),
        Binding("d", "move_down", "Move Down"),
        Binding("shift+down", "move_down", "Move Down", show=False),
        Binding("c", "clear_queue", "Clear"),
    ]

    class JumpToTrack(Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    class MoveTrack(Message):
        def __init__(self, from_index: int, to_index: int) -> None:
            super().__init__()
            self.from_index = from_index
            self.to_index = to_index

    class RemoveTrack(Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    class ClearQueue(Message):
        pass

    def __init__(self, songs: list[Song], current_index: int) -> None:
        super().__init__()
        self._songs = list(songs)
        self._current_index = current_index

    def compose(self) -> ComposeResult:
        with Vertical(id="queue-dialog"):
            with Horizontal(id="queue-header"):
                yield Label(t("queue_title"), id="queue-title")
                yield Label(f"({len(self._songs)})", id="queue-count")
            yield Label(t("queue_empty"), id="queue-empty-label")
            yield ListView(id="queue-list")
            with Horizontal(id="queue-actions"):
                yield Button(t("queue_move_up"), id="queue-up-btn", classes="queue-btn")
                yield Button(t("queue_move_down"), id="queue-down-btn", classes="queue-btn")
                yield Button(t("queue_remove"), id="queue-remove-btn", classes="queue-btn")
                yield Label("", id="queue-actions-spacer")
                yield Button(t("queue_clear_btn"), id="queue-clear-btn", classes="queue-btn")
                yield Button(t("queue_close_btn"), id="queue-close-btn", classes="queue-btn")

    def on_mount(self) -> None:
        self.refresh_queue(self._songs, self._current_index)

    def refresh_queue(self, songs: list[Song], current_index: int, *, focus_index: int | None = None) -> None:
        """Re-renders the queue items and updates empty-state visibility."""
        self._songs = list(songs)
        self._current_index = current_index

        with contextlib.suppress(NoMatches):
            self.query_one("#queue-count", Label).update(f"({len(self._songs)})")
            empty_label = self.query_one("#queue-empty-label", Label)
            list_view = self.query_one("#queue-list", ListView)

            previous_index = list_view.index
            list_view.clear()

            has_songs = len(self._songs) > 0
            empty_label.display = not has_songs
            list_view.display = has_songs

            if has_songs:
                items = [
                    _QueueItem(idx, song, is_active=(idx == self._current_index))
                    for idx, song in enumerate(self._songs)
                ]
                list_view.mount(*items)
                target_idx = focus_index if focus_index is not None else previous_index
                if target_idx is None or target_idx < 0:
                    target_idx = max(0, min(self._current_index, len(self._songs) - 1))
                else:
                    target_idx = min(target_idx, len(self._songs) - 1)
                list_view.index = target_idx

    def _selected_index(self) -> int | None:
        if not self._songs:
            return None
        with contextlib.suppress(NoMatches):
            list_view = self.query_one("#queue-list", ListView)
            idx = list_view.index
            if idx is not None and 0 <= idx < len(self._songs):
                return idx
        return None

    def action_close_modal(self) -> None:
        self.dismiss()

    def action_move_up(self) -> None:
        idx = self._selected_index()
        if idx is not None and idx > 0:
            self.post_message(self.MoveTrack(idx, idx - 1))

    def action_move_down(self) -> None:
        idx = self._selected_index()
        if idx is not None and idx < len(self._songs) - 1:
            self.post_message(self.MoveTrack(idx, idx + 1))

    def action_remove_selected(self) -> None:
        idx = self._selected_index()
        if idx is not None:
            self.post_message(self.RemoveTrack(idx))

    def action_clear_queue(self) -> None:
        if self._songs:
            self.post_message(self.ClearQueue())

    @on(ListView.Selected, "#queue-list")
    def _on_item_selected(self, event: ListView.Selected) -> None:
        if isinstance(event.item, _QueueItem):
            self.post_message(self.JumpToTrack(event.item.queue_index))

    @on(Button.Pressed, "#queue-up-btn")
    def _on_up_pressed(self) -> None:
        self.action_move_up()

    @on(Button.Pressed, "#queue-down-btn")
    def _on_down_pressed(self) -> None:
        self.action_move_down()

    @on(Button.Pressed, "#queue-remove-btn")
    def _on_remove_pressed(self) -> None:
        self.action_remove_selected()

    @on(Button.Pressed, "#queue-clear-btn")
    def _on_clear_pressed(self) -> None:
        self.action_clear_queue()

    @on(Button.Pressed, "#queue-close-btn")
    def _on_close_pressed(self) -> None:
        self.action_close_modal()
