from pathlib import Path

from textual import events, on
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Button, Label, ListItem

from muplayer.domain import Song
from muplayer.interface.tui.helpers import format_time


class SongItem(ListItem):
    """Visual wrapper for rendering individual songs inside a ListView."""

    DEFAULT_CSS = (Path(__file__).parent / "song_item.tcss").read_text(encoding="utf-8")

    class RemoveRequested(Message):
        """Emitted when the user clicks the remove button on a removable song item."""

        def __init__(self, song_index: int) -> None:
            super().__init__()
            self.song_index = song_index

    def __init__(self, idx: int, song: Song, removable: bool = False, **kwargs):
        super().__init__(**kwargs)
        self.song_idx = idx
        self.song = song
        self.removable = removable

    def on_enter(self, event: events.Enter) -> None:
        self.add_class("-hover")

    def on_leave(self, event: events.Leave) -> None:
        self.remove_class("-hover")

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Label(str(self.song_idx), classes="song-idx")
            yield Label(self.song.title, classes="song-title")
            yield Label(self.song.artist, classes="song-artist")
            yield Label(format_time(self.song.duration), classes="song-duration")
            if self.removable:
                btn = Button("🗑", classes="remove-song-btn")
                btn.can_focus = False
                yield btn

    @on(Button.Pressed, ".remove-song-btn")
    def _on_remove_press(self, event: Button.Pressed) -> None:
        event.stop()
        self.post_message(self.RemoveRequested(self.song_idx - 1))
