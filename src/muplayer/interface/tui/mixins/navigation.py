from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

from textual import on
from textual.css.query import NoMatches
from textual.message_pump import MessagePump
from textual.widgets import ContentSwitcher, Input, ListView

from muplayer.domain import Song
from muplayer.infrastructure.i18n import set_locale, t
from muplayer.interface.tui.mixins.playback import PlaybackMixin
from muplayer.interface.tui.modals import Configurations, ConfirmModal, HelpModal, SelectPlaylistModal
from muplayer.interface.tui.views import DiscoverView, HomeView
from muplayer.interface.tui.widgets import Header, MiniPlayer, Sidebar, SongItem, SongList

if TYPE_CHECKING:
    from muplayer.application.config_service import ConfigService
    from muplayer.application.library_service import LibraryService
    from muplayer.application.playback_service import PlaybackService


class NavigationMixin(MessagePump):
    """Mixin responsible for view switching, playlist management, modal screens, and i18n translation updates."""

    playback_service: PlaybackService
    library_service: LibraryService
    config_service: ConfigService
    active_view: str
    update_timer: Any

    def watch_active_view(self, active_view: str) -> None:
        """Single point of contact with ContentSwitcher — reacts to the active_view reactive."""
        with contextlib.suppress(NoMatches):
            self.query_one(ContentSwitcher).current = active_view

    def _show_main_content(self, panel_id: str) -> None:
        """Switches the inner ContentSwitcher panel (home-view vs song-list-view)."""
        with contextlib.suppress(NoMatches):
            self.query_one("#main-content-switcher", ContentSwitcher).current = panel_id
        self.active_view = "dashboard-view"

    def _resolve_target_song(self) -> Song | None:
        """Returns the highlighted SongItem's song if focused on a song list, else None."""
        focused = getattr(self, "focused", None)
        if (
            isinstance(focused, ListView)
            and focused.id in ("song-playlist", "song-results")
            and isinstance(focused.highlighted_child, SongItem)
        ):
            return focused.highlighted_child.song
        return None

    async def action_add_to_playlist(self) -> None:
        """Opens playlist modal for the highlighted list song or active song."""
        target_song = self._resolve_target_song()
        if not target_song:
            self.notify(t("no_active_song"), severity="warning")
            return

        playlists = await self.library_service.get_playlists()

        def handle_modal_result(selected_name: str | None) -> None:
            if selected_name:
                self.run_worker(
                    self._async_add_to_playlist(selected_name, target_song),
                    exclusive=False,
                )

        self.push_screen(SelectPlaylistModal(playlists), handle_modal_result)

    async def _async_add_to_playlist(self, playlist_name: str, song: Song) -> None:
        """Async worker delegating playlist operations to LibraryService."""
        success, msg_key, msg_params = await self.library_service.add_song_to_playlist(playlist_name, song)
        severity = "information" if success else "error"
        self.notify(t(msg_key, **msg_params), severity=severity)

        if success:
            playlists = await self.library_service.get_playlists()
            with contextlib.suppress(NoMatches):
                self.query_one(Sidebar).playlist_names = [p.name for p in playlists]
            if updated := await self.library_service.get_playlist_by_name(playlist_name):
                with contextlib.suppress(NoMatches):
                    self.query_one(SongList).songs = updated.songs

    @on(Sidebar.PlaylistSelected)
    async def _handle_playlist_selection(self, event: Sidebar.PlaylistSelected) -> None:
        playlist = await self.library_service.get_playlist_by_name(event.name)
        songs = playlist.songs if playlist else []

        with contextlib.suppress(NoMatches):
            song_list = self.query_one(SongList)
            song_list.playlist_name = event.name
            song_list.songs = songs
            song_list.title = event.name
            song_list.show_header = True
        self._show_main_content("song-list-view")

    @on(SongList.RemoveSongRequested)
    async def _handle_remove_song(self, event: SongList.RemoveSongRequested) -> None:
        success, msg_key, msg_params = await self.library_service.remove_song_from_playlist(
            event.playlist_name, event.song_index
        )
        self.notify(t(msg_key, **msg_params), severity="information" if success else "error")

        if success:
            updated = await self.library_service.get_playlist_by_name(event.playlist_name)
            with contextlib.suppress(NoMatches):
                song_list = self.query_one(SongList)
                if song_list.playlist_name == event.playlist_name:
                    song_list.songs = updated.songs if updated else []

    @on(SongList.DeletePlaylistRequested)
    def _handle_delete_playlist(self, event: SongList.DeletePlaylistRequested) -> None:
        def on_confirm(confirmed: bool | None) -> None:
            if confirmed:
                self.run_worker(self._async_delete_playlist(event.playlist_name), exclusive=False)

        self.push_screen(
            ConfirmModal(
                title=t("confirm_delete_playlist_title"),
                message=t("confirm_delete_playlist_msg", name=event.playlist_name),
                confirm_label=t("confirm_btn_delete"),
            ),
            on_confirm,
        )

    async def _async_delete_playlist(self, playlist_name: str) -> None:
        success, msg_key, msg_params = await self.library_service.delete_playlist(playlist_name)
        self.notify(t(msg_key, **msg_params), severity="information" if success else "error")

        if success:
            playlists = await self.library_service.get_playlists()
            with contextlib.suppress(NoMatches):
                self.query_one(Sidebar).playlist_names = [p.name for p in playlists]
            with contextlib.suppress(NoMatches):
                song_list = self.query_one(SongList)
                song_list.playlist_name = None
                song_list.songs = []
                song_list.title = ""
            self._show_main_content("home-view")

    @on(Sidebar.HistoryRequested)
    async def _handle_history_requested(self, event: Sidebar.HistoryRequested) -> None:
        history = await self.library_service.get_history()
        with contextlib.suppress(NoMatches):
            song_list = self.query_one(SongList)
            song_list.playlist_name = None
            song_list.title = ""
            song_list.songs = history
            song_list.show_header = False
        self._show_main_content("song-list-view")

    @on(Sidebar.HomeRequested)
    @on(Header.HomeCalled)
    def _handle_home(self, event: Any) -> None:
        self._show_main_content("home-view")

    @on(Sidebar.DiscoverRequested)
    def _handle_discover(self, event: Any) -> None:
        self._show_main_content("discover-view")

    @on(PlaybackMixin.TrackStarted)
    def _handle_track_started(self, event: PlaybackMixin.TrackStarted) -> None:
        self.run_worker(self.library_service.add_to_history(event.song), exclusive=False)

    def _refresh_ui_translations(self) -> None:
        for widget_cls in (Header, Sidebar, SongList, MiniPlayer, HomeView, DiscoverView):
            with contextlib.suppress(NoMatches):
                w = self.query_one(widget_cls)
                if hasattr(w, "update_translations"):
                    w.update_translations()

    @on(Header.SettingsCalled)
    def _handle_settings(self, event: Any) -> None:
        def check_settings(new_settings: dict[str, Any] | None) -> None:
            if new_settings:
                self.config_service.update(**new_settings)
                if "language" in new_settings:
                    set_locale(new_settings["language"])
                    self._refresh_ui_translations()
                if "theme" in new_settings:
                    self.theme = new_settings["theme"]

        self.push_screen(Configurations(config=self.config_service.config), check_settings)

    def action_focus_search(self) -> None:
        """Focus the header search box and select any existing text."""
        with contextlib.suppress(NoMatches):
            search_box = self.query_one("#search-box", Input)
            search_box.focus()
            search_box.action_select_all()

    def action_go_home(self) -> None:
        """Switch to HomeView and move focus to the sidebar menu."""
        self._show_main_content("home-view")
        with contextlib.suppress(NoMatches):
            self.query_one("#menu-list", ListView).focus()

    def action_open_settings(self) -> None:
        """Open the Configurations modal via keyboard shortcut."""
        self._handle_settings(None)

    def action_show_help(self) -> None:
        """Open the keyboard shortcuts HelpModal."""
        self.push_screen(HelpModal())

    def action_back_from_search(self) -> None:
        """Return to dashboard when in SearchView or when search input is focused."""
        focused = getattr(self, "focused", None)
        if self.active_view == "search-view" or (focused is not None and focused.id == "search-box"):
            self.active_view = "dashboard-view"
            with contextlib.suppress(NoMatches):
                self.query_one("#menu-list", ListView).focus()
