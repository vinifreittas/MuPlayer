import asyncio
import contextlib
import logging
from typing import Any, ClassVar

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.widgets import ContentSwitcher, ListView

from muplayer.application.config_service import ConfigService
from muplayer.application.library_service import LibraryService
from muplayer.application.playback_service import PlaybackService
from muplayer.application.search_service import SearchService
from muplayer.infrastructure.i18n import set_locale, t
from muplayer.infrastructure.system.package_updater import check_for_updates_cached
from muplayer.interface.tui.mixins import NavigationMixin, PlaybackMixin, SearchMixin
from muplayer.interface.tui.modals import TerminalTooSmallScreen
from muplayer.interface.tui.views import DiscoverView, HomeView, SearchView
from muplayer.interface.tui.widgets import Header, MiniPlayer, Sidebar, SongList

logger = logging.getLogger(__name__)


class MuPlayer(PlaybackMixin, SearchMixin, NavigationMixin, App[None]):
    """A professional, thread-safe TUI Music Player using Textual."""

    TITLE = "MuPlayer"
    CSS_PATH = "style.tcss"
    ENABLE_COMMAND_PALETTE: ClassVar[bool] = False
    MIN_TERMINAL_COLS: ClassVar[int] = 80
    MIN_TERMINAL_ROWS: ClassVar[int] = 24
    BINDINGS: ClassVar = [
        Binding("space", "toggle_play", "Play/Pause"),
        Binding("ctrl+up", "volume_up", "Vol +", show=False),
        Binding("ctrl+down", "volume_down", "Vol -", show=False),
        Binding("ctrl+right", "next_track", "Next", show=False),
        Binding("ctrl+left", "prev_track", "Prev", show=False),
        Binding("ctrl+s", "toggle_shuffle", "Shuffle", show=False),
        Binding("ctrl+r", "toggle_repeat", "Repeat", show=False),
        Binding("ctrl+u", "open_queue", "Queue"),
        Binding("ctrl+n", "play_next", "Play Next", show=False),
        Binding("ctrl+e", "add_to_queue", "Add Queue", show=False),
        Binding("ctrl+a", "add_to_playlist", "Add Song"),
        Binding("ctrl+f", "focus_search", "Search"),
        Binding("ctrl+h", "go_home", "Home", show=False),
        Binding("f1", "show_help", "Help"),
        Binding("f2", "open_settings", "Settings", show=False),
        Binding("escape", "back_from_search", "Back", show=False),
    ]

    # Reactive state variables for UI bindings
    is_playing: reactive[bool] = reactive(False)
    current_time: reactive[int] = reactive(0)
    is_shuffling: reactive[bool] = reactive(False)
    is_repeating: reactive[bool] = reactive(False)
    active_view: reactive[str] = reactive("dashboard-view")

    def __init__(
        self,
        playback_service: PlaybackService,
        library_service: LibraryService,
        search_service: SearchService,
        config_service: ConfigService,
        cache: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.playback_service = playback_service
        self.library_service = library_service
        self.search_service = search_service
        self.config_service = config_service
        self.cache = cache
        self.update_timer = None

    def compose(self) -> ComposeResult:
        """Builds the primary visual structure of the application."""
        yield Header()
        with ContentSwitcher(initial="dashboard-view"):
            with Horizontal(id="dashboard-view"):
                yield Sidebar()
                with ContentSwitcher(initial="home-view", id="main-content-switcher"):
                    yield HomeView(id="home-view")
                    yield DiscoverView(id="discover-view")
                    yield SongList(id="song-list-view")
            yield SearchView(id="search-view")
        yield MiniPlayer()

    async def on_mount(self) -> None:
        """Handles asynchronous application initialization and resource wiring."""
        if self.config_service.config.theme in self.available_themes:
            self.theme = self.config_service.config.theme

        # Wire initial playlists to sidebar; start on HomeView (no song list shown)
        playlists = await self.library_service.get_playlists()
        with contextlib.suppress(NoMatches):
            self.query_one(Sidebar).playlist_names = [p.name for p in playlists] if playlists else []

        initial_vol = self.config_service.config.volume
        if not self.playback_service.set_volume(initial_vol):
            initial_vol = self.playback_service.get_volume()
        with contextlib.suppress(NoMatches):
            self.query_one(MiniPlayer).volume = initial_vol

        set_locale(self.config_service.config.language)
        self._refresh_ui_translations()

        self.update_timer = self.set_interval(1.0, self._update_playback_progress, pause=True)
        self._check_terminal_size(self.size.width, self.size.height)

        if self.config_service.config.check_updates is True:
            self.run_worker(self._check_for_updates_on_startup(), exclusive=False)

    async def _check_for_updates_on_startup(self) -> None:
        """Checks for available updates in a background thread without blocking startup."""
        try:
            is_available, _installed_sha, latest_sha, error = await asyncio.to_thread(
                check_for_updates_cached, self.cache
            )
        except Exception as e:
            logger.debug("Background update check failed: %s", e)
            return

        if error:
            logger.debug("Background update check skipped: %s", error)
            return

        if is_available and latest_sha:
            self.notify(
                t("update_available_notification", latest=latest_sha[:7]),
                severity="information",
                timeout=8,
            )

    def on_descendant_focus(self, event: events.DescendantFocus) -> None:
        """Auto-highlight the first item when tabbing into a non-empty ListView."""
        if isinstance(event.widget, ListView) and event.widget.index is None and len(event.widget.children) > 0:
            event.widget.index = 0

    def on_resize(self, event: events.Resize) -> None:
        """Handles terminal window resize events to enforce minimum dimensions."""
        self._check_terminal_size(event.size.width, event.size.height)

    def _check_terminal_size(self, width: int, height: int) -> None:
        """Ensures the terminal window meets minimum required dimensions."""
        is_too_small = width < self.MIN_TERMINAL_COLS or height < self.MIN_TERMINAL_ROWS
        is_screen_active = isinstance(self.screen, TerminalTooSmallScreen)

        if is_too_small:
            if is_screen_active:
                self.screen.update_dimensions(width, height)
            else:
                self.push_screen(
                    TerminalTooSmallScreen(
                        current_width=width,
                        current_height=height,
                        min_width=self.MIN_TERMINAL_COLS,
                        min_height=self.MIN_TERMINAL_ROWS,
                    )
                )
        elif is_screen_active:
            self.pop_screen()
