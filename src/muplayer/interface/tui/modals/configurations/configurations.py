from typing import ClassVar

from textual import events, on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Label, Select, Static, Switch

from muplayer.domain import AppConfig
from muplayer.infrastructure.i18n import t


class Configurations(ModalScreen):
    CSS_PATH = "configurations.tcss"
    BINDINGS: ClassVar = [("escape", "dismiss", "Close")]

    def __init__(self, config: AppConfig, **kwargs):
        super().__init__(**kwargs)
        self.app_config = config

    def compose(self) -> ComposeResult:
        with Vertical(id="container"):
            # A horizontal header container to neatly align the title and the close button
            with Horizontal(id="config-header"):
                yield Label(t("config_title"), id="config-title")
                yield Static("x", id="config-close-btn")

            # 1. Search Limit
            yield Label(t("config_search_limit"))
            yield Input(
                value=str(self.app_config.search_limit),
                placeholder="e.g., 15",
                id="config-search-limit",
                type="integer",
            )

            # 2. Language Selection
            yield Label(t("config_language"))
            yield Select(
                options=[("English", "en"), ("Português", "pt")], value=self.app_config.language, id="config-language"
            )

            # 3. Theme Selection
            yield Label(t("config_theme"))
            theme_options = [(name, name) for name in sorted(self.app.available_themes.keys())]
            current_theme = (
                self.app_config.theme if self.app_config.theme in self.app.available_themes else "textual-dark"
            )
            yield Select(
                options=theme_options,
                value=current_theme,
                id="config-theme",
            )

            # 4. Startup Update Check Toggle
            with Horizontal(classes="toggle-container"):
                yield Label(t("config_check_updates"))
                yield Switch(value=self.app_config.check_updates, id="config-check-updates")

    @on(events.Click, "#config-close-btn")
    def _on_close_click(self) -> None:
        self.action_dismiss()

    def action_dismiss(self) -> None:
        # Before dismissing, gather values and return them so app.py can save
        try:
            search_limit_val = int(self.query_one("#config-search-limit", Input).value)
        except ValueError:
            search_limit_val = 15

        theme_val = self.query_one("#config-theme", Select).value
        new_settings = {
            "search_limit": max(1, min(search_limit_val, 50)),  # clamp between 1 and 50
            "language": self.query_one("#config-language", Select).value,
            "theme": str(theme_val) if theme_val else "textual-dark",
            "check_updates": self.query_one("#config-check-updates", Switch).value,
        }
        self.dismiss(new_settings)
