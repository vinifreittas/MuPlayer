from unittest.mock import MagicMock

from muplayer.application.playback_service import PlaybackService
from muplayer.domain import Song


def test_playback_service_queue_and_selection():
    """Validates queue management and track selection in PlaybackService."""
    mock_audio_port = MagicMock()
    mock_media_port = MagicMock()

    service = PlaybackService(audio_player=mock_audio_port, media_provider=mock_media_port)

    song1 = Song(id=1, title="Song A", artist="Artist A", source="http://example.com/a")
    song2 = Song(id=2, title="Song B", artist="Artist B", source="http://example.com/b")
    songs = [song1, song2]

    idx = service.set_queue(songs, start_song=song2)
    assert idx == 1
    selected = service.select_track(idx)
    assert selected == song2
    assert service.active_song == song2

    # Select a track by index.
    selected_first = service.select_track(0)
    assert selected_first == song1
    assert service.active_song == song1

    # Next track without shuffle/repeat.
    assert service.get_next_index() == 1


def test_config_service_updates_and_volume():
    """Validates ConfigService behavior and settings/volume updates."""
    from muplayer.application.config_service import ConfigService
    from muplayer.domain.config import AppConfig

    mock_config_port = MagicMock()
    mock_config_port.get.return_value = AppConfig(volume=50, language="en", search_limit=15)

    config_service = ConfigService(config_port=mock_config_port)

    assert config_service.config.volume == 50
    assert config_service.config.theme == "rose-pine-moon"

    # Updating volume clamped
    clamped = config_service.update_volume(120)
    assert clamped == 100
    mock_config_port.update.assert_called_with(volume=100)

    # Updating settings with side-effect (language) and theme
    config_service.update(language="pt", search_limit=25, theme="nord")
    mock_config_port.update.assert_called_with(language="pt", search_limit=25, theme="nord")


def test_playback_service_queue_operations():
    """Validates queue insertion, reordering, removal, and clearing on PlaybackService."""
    service = PlaybackService(audio_player=MagicMock(), media_provider=MagicMock())
    s1 = Song(title="S1", artist="A1", source="u1")
    s2 = Song(title="S2", artist="A2", source="u2")

    idx, should_start = service.add_to_queue(s1)
    assert (idx, should_start) == (0, True)
    assert service.current_index == 0

    idx2, should_start2 = service.play_next(s2)
    assert (idx2, should_start2) == (1, False)
    assert service.current_queue == [s1, s2]

    assert service.move_queue_item(1, 0) is True
    assert service.current_queue == [s2, s1]
    assert service.current_index == 1

    active_changed, new_active = service.remove_from_queue(1)
    assert active_changed is True
    assert new_active == s2

    service.clear_queue(keep_active=True)
    assert service.current_queue == [s2]

    active_changed_last, new_active_last = service.remove_from_queue(0)
    assert active_changed_last is True
    assert new_active_last is None
    assert service.current_index == -1
