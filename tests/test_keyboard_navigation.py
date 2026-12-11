from unittest.mock import AsyncMock, MagicMock

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Button, Footer, Input, ListView

from muplayer.domain import Playlist, Song
from muplayer.infrastructure.i18n import set_locale, t
from muplayer.interface.tui.app import MuPlayer
from muplayer.interface.tui.modals import Configurations, HelpModal, SelectPlaylistModal, TerminalTooSmallScreen
from muplayer.interface.tui.views import SearchView
from muplayer.interface.tui.widgets import MiniPlayer, Sidebar, SongList


def _make_app(playlists: list[Playlist] | None = None) -> tuple[MuPlayer, MagicMock, MagicMock]:
    playlists = playlists or []
    playback = MagicMock()
    playback.active_song = None
    playback.is_playing = False
    playback.is_loading = False
    playback.set_volume.return_value = 50
    playback.get_volume.return_value = 50
    playback.toggle_shuffle.return_value = True
    playback.toggle_repeat.return_value = True

    library = MagicMock()
    library.get_playlists = AsyncMock(return_value=playlists)
    library.get_playlist_by_name = AsyncMock(side_effect=lambda n: next((p for p in playlists if p.name == n), None))
    library.get_history = AsyncMock(return_value=[])
    library.add_song_to_playlist = AsyncMock(return_value=(True, "Added"))
    library.remove_song_from_playlist = AsyncMock(return_value=(True, "Removed"))
    library.delete_playlist = AsyncMock(return_value=(True, "Deleted"))

    search = MagicMock()
    config = MagicMock()
    config.config.volume = 50
    config.config.language = "en"
    config.config.theme = "textual-dark"
    config.config.search_limit = 15

    app = MuPlayer(playback_service=playback, library_service=library, search_service=search, config_service=config)
    return app, playback, library


@pytest.mark.asyncio
async def test_header_settings_btn_focusable_and_activates_on_enter():
    app, _, _ = _make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        settings_btn = app.query_one("#settings-btn")
        assert settings_btn.can_focus is True
        settings_btn.focus()
        await pilot.pause()
        assert app.focused is settings_btn

        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, Configurations)


@pytest.mark.asyncio
async def test_tab_order_skips_miniplayer_and_song_item_trash_buttons():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Chill", songs=[song])
    app, _, _ = _make_app([pl])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Chill"))
        await pilot.pause()

        visited_ids: list[str | None] = []
        visited_classes: list[frozenset[str]] = []
        app.query_one("#search-box").focus()
        await pilot.pause()

        for _ in range(12):
            if app.focused is not None:
                visited_ids.append(app.focused.id)
                visited_classes.append(app.focused.classes)
            await pilot.press("tab")
            await pilot.pause()

        skipped_ids = {"prev-button", "play-button", "next-button", "repeat-btn", "shuffle-btn"}
        assert not (set(visited_ids) & skipped_ids)
        assert all("remove-song-btn" not in cls for cls in visited_classes)
        assert "search-box" in visited_ids
        assert "settings-btn" in visited_ids
        assert "menu-list" in visited_ids
        assert "playlist-items" in visited_ids


@pytest.mark.asyncio
async def test_miniplayer_buttons_remain_clickable():
    app, playback, _ = _make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        await pilot.click("#play-button")
        await pilot.pause()
        playback.toggle_play.assert_called_once()


@pytest.mark.asyncio
async def test_global_navigation_shortcuts_and_input_isolation():
    app, _, _ = _make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()

        # Ctrl+F focuses search input
        await pilot.press("ctrl+f")
        await pilot.pause()
        search_box = app.query_one("#search-box", Input)
        assert app.focused is search_box

        # Typing s, r, a, f, h, space inside Input must not trigger global shortcuts
        await pilot.press("s", "r", "a", "f", "h", "space")
        await pilot.pause()
        assert search_box.value == "srafh "
        assert app.is_shuffling is False
        assert app.is_repeating is False

        # Escape from SearchView / search-box returns to dashboard and focuses #menu-list
        app.active_view = "search-view"
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert app.active_view == "dashboard-view"
        assert app.focused is app.query_one("#menu-list")

        # Ctrl+S and Ctrl+R toggle shuffle and repeat outside Input
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert app.is_shuffling is True

        await pilot.press("ctrl+r")
        await pilot.pause()
        assert app.is_repeating is True

        # Ctrl+H navigates to Home
        app._show_main_content("discover-view")
        await pilot.pause()
        await pilot.press("ctrl+h")
        await pilot.pause()
        assert app.active_view == "dashboard-view"
        assert app.query_one("#main-content-switcher").current == "home-view"

        # F2 opens Configurations
        await pilot.press("f2")
        await pilot.pause()
        assert isinstance(app.screen, Configurations)


@pytest.mark.asyncio
async def test_footer_mounted_at_80x24():
    app, _, _ = _make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        footer = app.query_one(Footer)
        miniplayer = app.query_one(MiniPlayer)
        assert footer is not None
        assert not isinstance(app.screen, TerminalTooSmallScreen)
        # Footer must sit below MiniPlayer without overlapping MiniPlayer's progress bar
        assert miniplayer.region.bottom <= footer.region.y


@pytest.mark.asyncio
async def test_ctrl_a_adds_highlighted_song_when_list_focused_and_no_active_song():
    search_song = Song(title="Found Track", artist="Artist", duration=120, source="https://yt/found")
    pl = Playlist(id=1, name="Favorites", songs=[])
    app, playback, library = _make_app([pl])
    playback.active_song = None

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        search_view = app.query_one(SearchView)
        search_view.search_results = [search_song]
        app.active_view = "search-view"
        await pilot.pause()

        results_lv = search_view.query_one("#song-results", ListView)
        results_lv.focus()
        results_lv.index = 0
        await pilot.pause()

        await pilot.press("ctrl+a")
        await pilot.pause()
        assert isinstance(app.screen, SelectPlaylistModal)

        await pilot.press("enter")
        await pilot.pause()
        app.screen.query_one("#confirm-btn").focus()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        library.add_song_to_playlist.assert_awaited_once_with("Favorites", search_song)


@pytest.mark.asyncio
async def test_ctrl_a_falls_back_to_active_song_outside_song_list():
    active_song = Song(title="Playing Track", artist="Artist", duration=180, source="https://yt/active")
    pl = Playlist(id=1, name="Favorites", songs=[])
    app, playback, _ = _make_app([pl])
    playback.active_song = active_song

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.query_one("#menu-list", ListView).focus()
        await pilot.pause()

        await pilot.press("ctrl+a")
        await pilot.pause()
        assert isinstance(app.screen, SelectPlaylistModal)


@pytest.mark.asyncio
async def test_delete_removes_highlighted_song_in_playlist_only():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Rock", songs=[song])
    app, _, library = _make_app([pl])
    library.get_history = AsyncMock(return_value=[song])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Rock"))
        await pilot.pause()

        song_list = app.query_one(SongList)
        lv = song_list.query_one("#song-playlist", ListView)
        lv.focus()
        lv.index = 0
        await pilot.pause()

        pl.songs = []
        await pilot.press("delete")
        await pilot.pause()
        library.remove_song_from_playlist.assert_awaited_once_with("Rock", 0)

        # Switch to History (playlist_name is None) -> Delete must be a no-op
        app.post_message(Sidebar.HistoryRequested())
        await pilot.pause()
        lv.focus()
        lv.index = 0
        await pilot.pause()

        await pilot.press("delete")
        await pilot.pause()
        assert library.remove_song_from_playlist.await_count == 1


def test_help_i18n_keys_en_and_pt():
    keys = [
        "help_modal_title",
        "help_section_playback",
        "help_section_navigation",
        "help_section_lists",
        "help_section_modals",
        "help_btn_close",
    ]
    for locale in ("en", "pt"):
        set_locale(locale)
        for key in keys:
            assert t(key) != key


@pytest.mark.asyncio
async def test_f1_opens_and_dismisses_help_modal():
    app, _, _ = _make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, HelpModal)

        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, HelpModal)

        await pilot.press("f1")
        await pilot.pause()
        assert isinstance(app.screen, HelpModal)

        await pilot.press("f1")
        await pilot.pause()
        assert not isinstance(app.screen, HelpModal)


@pytest.mark.asyncio
async def test_help_modal_fits_80x24_without_clipping_or_horizontal_overflow():
    for locale in ("en", "pt"):
        set_locale(locale)
        app, _, _ = _make_app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("f1")
            await pilot.pause()
            assert isinstance(app.screen, HelpModal)
            container = app.screen.query_one("#help-modal-container")
            close_btn = app.screen.query_one("#help-close-btn", Button)
            body = app.screen.query_one("#help-modal-body", VerticalScroll)
            assert close_btn.region.bottom <= container.region.bottom
            assert body.max_scroll_x == 0


@pytest.mark.asyncio
async def test_delete_ignored_when_song_list_button_focused_and_space_always_toggles_play():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Rock", songs=[song])
    app, playback, library = _make_app([pl])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Rock"))
        await pilot.pause()

        delete_btn = app.query_one("#delete-playlist-btn", Button)
        delete_btn.focus()
        await pilot.pause()
        await pilot.press("delete")
        await pilot.pause()
        library.remove_song_from_playlist.assert_not_awaited()

        play_all_btn = app.query_one("#play-all-btn", Button)
        play_all_btn.focus()
        await pilot.pause()
        await pilot.press("space")
        await pilot.pause()
        playback.toggle_play.assert_called_once()
        playback.set_queue.assert_not_called()

        # Space on #settings-btn must also toggle play, not open Configurations
        settings_btn = app.query_one("#settings-btn")
        settings_btn.focus()
        await pilot.pause()
        await pilot.press("space")
        await pilot.pause()
        assert playback.toggle_play.call_count == 2
        assert not isinstance(app.screen, Configurations)


@pytest.mark.asyncio
async def test_listview_auto_highlights_first_item_on_focus():
    song = Song(title="T1", artist="A1", duration=90, source="https://yt/1")
    pl = Playlist(id=1, name="Rock", songs=[song])
    app, _, _ = _make_app([pl])

    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        app.post_message(Sidebar.PlaylistSelected("Rock"))
        await pilot.pause()

        lv = app.query_one("#song-playlist", ListView)
        lv.index = None
        lv.focus()
        await pilot.pause()
        assert lv.index == 0
