from unittest.mock import AsyncMock, MagicMock

import pytest
from textual.app import App, ComposeResult
from textual.widgets import ContentSwitcher, ListView, Static

from muplayer.domain import Playlist, Song
from muplayer.infrastructure.i18n import set_locale, t
from muplayer.interface.tui.app import MuPlayer
from muplayer.interface.tui.modals import ConfirmModal
from muplayer.interface.tui.widgets import Sidebar
from muplayer.interface.tui.widgets.song_item import SongItem
from muplayer.interface.tui.widgets.song_list import SongList


def test_deletion_i18n_keys_en_and_pt():
    set_locale("en")
    assert t("delete_playlist_btn") != "delete_playlist_btn"
    assert t("confirm_delete_playlist_title") != "confirm_delete_playlist_title"
    assert "Rock" in t("confirm_delete_playlist_msg", name="Rock")
    assert t("confirm_btn_delete") != "confirm_btn_delete"

    set_locale("pt")
    assert t("delete_playlist_btn") != "delete_playlist_btn"
    assert t("confirm_delete_playlist_title") != "confirm_delete_playlist_title"
    assert "Rock" in t("confirm_delete_playlist_msg", name="Rock")
    assert t("confirm_btn_delete") != "confirm_btn_delete"


@pytest.mark.asyncio
async def test_confirm_modal_confirm_cancel_and_escape():
    results: list[bool | None] = []

    class DummyApp(App):
        def compose(self) -> ComposeResult:
            yield Static("host")

    app = DummyApp()
    async with app.run_test(size=(80, 24)) as pilot:
        app.push_screen(ConfirmModal("Title", "Delete?"), results.append)
        await pilot.pause()
        await pilot.click("#confirm-delete-btn")
        await pilot.pause()
        assert results[-1] is True

        app.push_screen(ConfirmModal("Title", "Delete?"), results.append)
        await pilot.pause()
        await pilot.click("#cancel-delete-btn")
        await pilot.pause()
        assert results[-1] is False

        app.push_screen(ConfirmModal("Title", "Delete?"), results.append)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert results[-1] is False


@pytest.mark.asyncio
async def test_song_item_removable_button_visibility_and_click_does_not_select():
    song = Song(title="Track 1", artist="Artist", duration=120, source="https://yt/1")
    removed_indices: list[int] = []
    selected_count = 0

    class DummyApp(App):
        def compose(self) -> ComposeResult:
            yield ListView(
                SongItem(1, song, removable=False, id="item-readonly"),
                SongItem(2, song, removable=True, id="item-removable"),
            )

        def on_song_item_remove_requested(self, event: SongItem.RemoveRequested) -> None:
            removed_indices.append(event.song_index)

        def on_list_view_selected(self, event: ListView.Selected) -> None:
            nonlocal selected_count
            selected_count += 1

    app = DummyApp()
    async with app.run_test(size=(80, 24)) as pilot:
        readonly = app.query_one("#item-readonly", SongItem)
        removable = app.query_one("#item-removable", SongItem)

        assert len(readonly.query(".remove-song-btn")) == 0
        btn = removable.query_one(".remove-song-btn")
        assert str(btn.label) == "🗑"

        await pilot.click("#item-removable .remove-song-btn")
        await pilot.pause()

        assert removed_indices == [1]
        assert selected_count == 0


@pytest.mark.asyncio
async def test_song_list_emits_remove_and_delete_events_only_for_playlists():
    songs = [Song(title="S1", artist="A1", duration=100, source="https://yt/1")]
    removed: list[tuple[str, int]] = []
    deleted_playlists: list[str] = []

    class DummyApp(App):
        def compose(self) -> ComposeResult:
            yield SongList()

        def on_song_list_remove_song_requested(self, event: SongList.RemoveSongRequested) -> None:
            removed.append((event.playlist_name, event.song_index))

        def on_song_list_delete_playlist_requested(self, event: SongList.DeletePlaylistRequested) -> None:
            deleted_playlists.append(event.playlist_name)

    app = DummyApp()
    async with app.run_test(size=(80, 24)) as pilot:
        sl = app.query_one(SongList)
        sl.playlist_name = None
        sl.songs = songs
        await pilot.pause()

        assert sl.query_one("#delete-playlist-btn").display is False
        assert len(sl.query(".remove-song-btn")) == 0

        sl.playlist_name = "Favorites"
        sl.songs = songs
        await pilot.pause()

        assert sl.query_one("#delete-playlist-btn").display is True
        await pilot.click(".remove-song-btn")
        await pilot.click("#delete-playlist-btn")
        await pilot.pause()

        assert removed == [("Favorites", 0)]
        assert deleted_playlists == ["Favorites"]


def _make_app(playlists: list[Playlist]) -> tuple[MuPlayer, MagicMock]:
    playback = MagicMock()
    playback.set_volume.return_value = True
    playback.get_volume.return_value = 50
    playback.active_song = None

    library = MagicMock()
    library.get_playlists = AsyncMock(return_value=playlists)
    library.get_playlist_by_name = AsyncMock(side_effect=lambda n: next((p for p in playlists if p.name == n), None))
    library.get_history = AsyncMock(return_value=[])
    library.remove_song_from_playlist = AsyncMock(
        return_value=(True, "song_removed_from_playlist", {"playlist": "Rock"})
    )
    library.delete_playlist = AsyncMock(return_value=(True, "playlist_deleted", {"playlist": "Rock"}))

    search = MagicMock()
    config = MagicMock()
    config.config.volume = 50
    config.config.language = "en"
    config.config.theme = "textual-dark"

    app = MuPlayer(playback_service=playback, library_service=library, search_service=search, config_service=config)
    return app, library


@pytest.mark.asyncio
async def test_navigation_removes_song_and_keeps_empty_playlist():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Chill", songs=[song])
    app, library = _make_app([pl])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Chill"))
        await pilot.pause()

        pl.songs = []
        await pilot.click(".remove-song-btn")
        await pilot.pause()

        library.remove_song_from_playlist.assert_awaited_once_with("Chill", 0)
        assert app.query_one(SongList).songs == []
        assert app.query_one(Sidebar).playlist_names == ["Chill"]


@pytest.mark.asyncio
async def test_navigation_deletes_playlist_with_confirmation_and_cancel():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Chill", songs=[song])
    app, library = _make_app([pl])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Chill"))
        await pilot.pause()

        # Cancel first
        await pilot.click("#delete-playlist-btn")
        await pilot.pause()
        await pilot.click("#cancel-delete-btn")
        await pilot.pause()
        library.delete_playlist.assert_not_awaited()

        # Confirm deletion
        library.get_playlists = AsyncMock(return_value=[])
        await pilot.click("#delete-playlist-btn")
        await pilot.pause()
        await pilot.click("#confirm-delete-btn")
        await pilot.pause()

        library.delete_playlist.assert_awaited_once_with("Chill")
        assert app.query_one(Sidebar).playlist_names == []
        assert app.query_one(SongList).playlist_name is None
        assert app.query_one("#main-content-switcher", ContentSwitcher).current == "home-view"


@pytest.mark.asyncio
async def test_navigation_history_clears_playlist_name():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Chill", songs=[song])
    app, library = _make_app([pl])
    library.get_history = AsyncMock(return_value=[song])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Chill"))
        await pilot.pause()
        assert app.query_one(SongList).playlist_name == "Chill"

        app.post_message(Sidebar.HistoryRequested())
        await pilot.pause()
        assert app.query_one(SongList).playlist_name is None
        assert len(app.query_one(SongList).query(".remove-song-btn")) == 0
