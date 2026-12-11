import contextlib
from pathlib import Path
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Label, ListView

from muplayer.domain import Song
from muplayer.infrastructure.i18n import t
from muplayer.interface.tui.widgets.song_item import SongItem


class SongList(Vertical):
    """Isolated Widget responsible for listing the tracks of the selected playlist."""

    DEFAULT_CSS = (Path(__file__).parent / "song_list.tcss").read_text(encoding="utf-8")
    BINDINGS: ClassVar = [Binding("delete", "remove_highlighted_song", "Remove")]

    songs = reactive[list[Song]]([])
    title: reactive[str] = reactive("")
    show_header: reactive[bool] = reactive(True)
    playlist_name: reactive[str | None] = reactive(None)

    class SongSelected(Message):
        def __init__(self, song: Song, context_songs: list[Song], *, is_playlist: bool = False):
            super().__init__()
            self.song = song
            self.context_songs = context_songs
            self.is_playlist = is_playlist

    class PlayAll(Message):
        def __init__(self, context_songs: list[Song]):
            super().__init__()
            self.context_songs = context_songs

    class RemoveSongRequested(Message):
        def __init__(self, playlist_name: str, song_index: int) -> None:
            super().__init__()
            self.playlist_name = playlist_name
            self.song_index = song_index

    class DeletePlaylistRequested(Message):
        def __init__(self, playlist_name: str) -> None:
            super().__init__()
            self.playlist_name = playlist_name

    def compose(self) -> ComposeResult:
        with Horizontal(id="content-header"):
            yield Label(t("songs_title"), id="songs-header-title", classes="view-title")
            yield Button(t("delete_playlist_btn"), variant="error", id="delete-playlist-btn")
            yield Button(t("play_all_btn"), variant="primary", id="play-all-btn")

        yield ListView(id="song-playlist", classes="song-items")

    def on_mount(self) -> None:
        with contextlib.suppress(NoMatches):
            self.query_one("#delete-playlist-btn", Button).display = bool(self.playlist_name)

    def update_translations(self) -> None:
        """Update static label texts to match current locale."""
        with contextlib.suppress(NoMatches):
            self.query_one("#songs-header-title", Label).update(self.title or t("songs_title"))
            self.query_one("#play-all-btn", Button).label = t("play_all_btn")
            self.query_one("#delete-playlist-btn", Button).label = t("delete_playlist_btn")

    def watch_title(self, title: str) -> None:
        with contextlib.suppress(NoMatches):
            self.query_one("#songs-header-title", Label).update(title or t("songs_title"))

    def watch_show_header(self, show: bool) -> None:
        with contextlib.suppress(NoMatches):
            self.query_one("#content-header").display = show

    def watch_playlist_name(self, playlist_name: str | None) -> None:
        with contextlib.suppress(NoMatches):
            self.query_one("#delete-playlist-btn", Button).display = bool(playlist_name)
        if self.songs:
            self._render_songs(self.songs)

    def watch_songs(self, songs: list[Song]) -> None:
        self._render_songs(songs)

    def _render_songs(self, songs: list[Song]) -> None:
        with contextlib.suppress(NoMatches):
            song_listview = self.query_one("#song-playlist", ListView)
            song_listview.clear()
            if songs:
                removable = bool(self.playlist_name)
                items = [SongItem(idx, song, removable=removable) for idx, song in enumerate(songs, start=1)]
                song_listview.mount(*items)

    @on(ListView.Selected, ".song-items")
    def _on_song_click(self, event: ListView.Selected) -> None:
        if isinstance(event.item, SongItem):
            self.post_message(self.SongSelected(event.item.song, self.songs, is_playlist=bool(self.playlist_name)))

    @on(Button.Pressed, "#play-all-btn")
    def _on_play_all_press(self) -> None:
        if self.songs:
            self.post_message(self.PlayAll(self.songs))

    @on(SongItem.RemoveRequested)
    def _on_song_remove_requested(self, event: SongItem.RemoveRequested) -> None:
        if self.playlist_name:
            self.post_message(self.RemoveSongRequested(self.playlist_name, event.song_index))

    @on(Button.Pressed, "#delete-playlist-btn")
    def _on_delete_playlist_press(self) -> None:
        if self.playlist_name:
            self.post_message(self.DeletePlaylistRequested(self.playlist_name))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "remove_highlighted_song":
            with contextlib.suppress(NoMatches):
                return bool(self.playlist_name) and self.query_one("#song-playlist", ListView).has_focus
            return False
        return True

    def action_remove_highlighted_song(self) -> None:
        """Remove the currently highlighted song when viewing a user playlist."""
        if not self.playlist_name:
            return
        with contextlib.suppress(NoMatches):
            lv = self.query_one("#song-playlist", ListView)
            if lv.has_focus and isinstance(lv.highlighted_child, SongItem):
                self.post_message(self.RemoveSongRequested(self.playlist_name, lv.highlighted_child.song_idx - 1))
