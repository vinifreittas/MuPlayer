from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from muplayer.infrastructure.i18n import t


class ConfirmModal(ModalScreen[bool]):
    """Reusable confirmation modal returning True on confirm or False on cancel."""

    CSS_PATH = "confirm_modal.tcss"
    BINDINGS: ClassVar = [("escape", "cancel", "Cancel")]

    def __init__(
        self,
        title: str,
        message: str,
        confirm_label: str | None = None,
        cancel_label: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._title = title
        self._message = message
        self._confirm_label = confirm_label or t("confirm_btn_delete")
        self._cancel_label = cancel_label or t("modal_btn_cancel")

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-modal-container"):
            yield Static(self._title, id="confirm-modal-title")
            yield Label(self._message, id="confirm-modal-message")
            with Horizontal(id="confirm-modal-buttons"):
                yield Button(self._cancel_label, variant="default", id="cancel-delete-btn")
                yield Button(self._confirm_label, variant="error", id="confirm-delete-btn")

    @on(Button.Pressed, "#confirm-delete-btn")
    def _on_confirm(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#cancel-delete-btn")
    def _on_cancel(self) -> None:
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)
