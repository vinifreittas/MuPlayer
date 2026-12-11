import pytest
from textual.app import App, ComposeResult

from muplayer.domain import Song
from muplayer.infrastructure.i18n import t
from muplayer.interface.tui.modals import QueueModal


class _QueueHostApp(App[None]):
    def __init__(self, songs: list[Song], current_index: int) -> None:
        super().__init__()
        self.songs = songs
        self.current_index = current_index
        self.events: list[object] = []

    def compose(self) -> ComposeResult:
        return []

    def open_queue(self) -> QueueModal:
        modal = QueueModal(self.songs, self.current_index)
        self.push_screen(modal)
        return modal

    def on_queue_modal_jump_to_track(self, msg: QueueModal.JumpToTrack) -> None:
        self.events.append(msg)

    def on_queue_modal_move_track(self, msg: QueueModal.MoveTrack) -> None:
        self.events.append(msg)

    def on_queue_modal_remove_track(self, msg: QueueModal.RemoveTrack) -> None:
        self.events.append(msg)

    def on_queue_modal_clear_queue(self, msg: QueueModal.ClearQueue) -> None:
        self.events.append(msg)


@pytest.mark.asyncio
async def test_queue_modal_empty_safe_noops():
    app = _QueueHostApp([], -1)
    async with app.run_test(size=(80, 24)) as pilot:
        modal = app.open_queue()
        await pilot.pause()

        assert modal.query_one("#queue-empty-label").display is True
        assert str(modal.query_one("#queue-empty-label").render()) == t("queue_empty")

        await pilot.press("u", "d", "delete", "enter")
        assert app.events == []

        await pilot.press("escape")
        await pilot.pause()
        assert len(app.screen_stack) == 1


@pytest.mark.asyncio
async def test_queue_modal_actions_and_css_at_80x24():
    songs = [
        Song(title="Track 1", artist="Artist 1", duration=120, source="u1"),
        Song(title="Track 2", artist="Artist 2", duration=180, source="u2"),
        Song(title="Track 3", artist="Artist 3", duration=200, source="u3"),
    ]
    app = _QueueHostApp(songs, 1)
    async with app.run_test(size=(80, 24)) as pilot:
        modal = app.open_queue()
        await pilot.pause()

        assert modal.styles.background.a == 0
        assert modal.query_one("#queue-empty-label").display is False

        # Move second item (index 1) up to 0
        list_view = modal.query_one("#queue-list")
        list_view.index = 1
        await pilot.press("u")
        assert any(isinstance(e, QueueModal.MoveTrack) and (e.from_index, e.to_index) == (1, 0) for e in app.events)

        # Move second item down to 2
        list_view.index = 1
        await pilot.press("d")
        assert any(isinstance(e, QueueModal.MoveTrack) and (e.from_index, e.to_index) == (1, 2) for e in app.events)

        # Remove item at index 2
        list_view.index = 2
        await pilot.press("delete")
        assert any(isinstance(e, QueueModal.RemoveTrack) and e.index == 2 for e in app.events)

        # Jump to track at index 0
        list_view.index = 0
        await pilot.press("enter")
        assert any(isinstance(e, QueueModal.JumpToTrack) and e.index == 0 for e in app.events)

        # Clear upcoming
        await pilot.press("c")
        assert any(isinstance(e, QueueModal.ClearQueue) for e in app.events)
