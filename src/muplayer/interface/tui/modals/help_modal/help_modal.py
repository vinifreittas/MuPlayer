from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from muplayer.infrastructure.i18n import t


class HelpModal(ModalScreen[None]):
    """Modal displaying all keyboard shortcuts grouped by category."""

    CSS_PATH = "help_modal.tcss"
    BINDINGS: ClassVar = [
        ("escape", "dismiss_help", "Close"),
        ("f1", "dismiss_help", "Close"),
    ]

    def compose(self) -> ComposeResult:
        sections: list[tuple[str, list[tuple[str, str]]]] = [
            (
                t("help_section_playback"),
                [
                    ("Space", t("help_key_play_pause")),
                    ("Ctrl+Up / Ctrl+Down", t("help_key_volume")),
                    ("Ctrl+Left / Ctrl+Right", t("help_key_prev_next")),
                    ("Ctrl+S", t("help_key_shuffle")),
                    ("Ctrl+R", t("help_key_repeat")),
                    ("Ctrl+U", t("help_key_open_queue")),
                ],
            ),
            (
                t("help_section_navigation"),
                [
                    ("Tab / Shift+Tab", t("help_key_tab")),
                    ("Ctrl+F", t("help_key_search")),
                    ("Ctrl+H", t("help_key_home")),
                    ("F2", t("help_key_settings")),
                    ("F1", t("help_key_help")),
                    ("Esc", t("help_key_back_search")),
                ],
            ),
            (
                t("help_section_lists"),
                [
                    ("Up / Down / Enter", t("help_key_list_nav")),
                    ("Ctrl+A", t("help_key_add_playlist")),
                    ("Ctrl+N", t("help_key_play_next")),
                    ("Ctrl+E", t("help_key_add_queue")),
                    ("Delete", t("help_key_remove_song")),
                ],
            ),
            (
                t("help_section_modals"),
                [
                    ("Esc", t("help_key_close_modal")),
                ],
            ),
        ]

        with Vertical(id="help-modal-container"):
            yield Static(t("help_modal_title"), id="help-modal-title")
            with VerticalScroll(id="help-modal-body"):
                for section_title, items in sections:
                    yield Label(section_title, classes="help-section-title")
                    for key, desc in items:
                        yield Label(f"  {key:<22} {desc}", classes="help-row")
            yield Button(t("help_btn_close"), id="help-close-btn")

    @on(Button.Pressed, "#help-close-btn")
    def _on_close(self) -> None:
        self.dismiss(None)

    def action_dismiss_help(self) -> None:
        self.dismiss(None)
