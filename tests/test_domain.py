import pytest
from pydantic import ValidationError

from muplayer.domain import Playlist, QueueState, Song


def test_song_methods():
    """Validates Song entity methods and properties with a required source."""
    song_valid = Song(title="Track 1", artist="Artist", duration=120, source="http://example.com/audio")
    assert song_valid.duration == 120
    assert song_valid.source == "http://example.com/audio"

    # An empty or whitespace-only source should raise ValidationError.
    with pytest.raises(ValidationError):
        Song(title="Track 2", artist="Artist", duration=100, source="   ")

    # A missing source should raise ValidationError.
    with pytest.raises(ValidationError):
        Song(title="Track 3", artist="Artist", duration=100)  # type: ignore[call-arg]


def test_playlist_methods():
    """Validates Playlist entity calculation and lookup methods."""
    song1 = Song(id=10, title="Song 1", artist="Artist 1", duration=100, source="http://example.com/1")
    song2 = Song(id=20, title="Song 2", artist="Artist 2", duration=250, source="http://example.com/2")
    playlist = Playlist(name="Favorites", songs=[song1, song2])

    assert playlist.name == "Favorites"
    assert playlist.song_count == 2
    other_song = Song(id=999, title="Song 3", artist="Artist 3", duration=60, source="http://example.com/3")
    assert playlist.contains_song(song1) is True
    assert playlist.contains_song(song2) is True
    assert playlist.contains_song(other_song) is False


def test_queue_state_methods():
    """Validates the pure navigation and queue management methods in QueueState."""
    queue = QueueState()
    song1 = Song(id=1, title="Song A", artist="Artist A", source="http://a.com")
    song2 = Song(id=2, title="Song B", artist="Artist B", source="http://b.com")
    songs = [song1, song2]

    # set_songs & select_track
    idx = queue.set_songs(songs, start_song=song2)
    assert idx == 1
    assert queue.select_track(1) == song2
    assert queue.active_song == song2

    # shuffle & repeat toggles
    assert queue.is_shuffling is False
    assert queue.toggle_shuffle() is True
    assert queue.is_shuffling is True

    assert queue.is_repeating is False
    assert queue.toggle_repeat() is True
    assert queue.is_repeating is True
    queue.toggle_shuffle()  # disable shuffle for deterministic repeat test

    # get_next_index using internal state
    assert queue.get_next_index() == 1  # repeating enabled -> loops current track (index 1)

    queue.toggle_repeat()  # disable repeat
    assert queue.get_next_index() is None

    queue.select_track(0)
    assert queue.get_next_index() == 1

    # get_prev_index
    assert queue.get_prev_index(current_time=1) == 0
    assert queue.get_prev_index(current_time=5) == 0  # > 3 seconds keeps current index

    # clear
    queue.clear()
    assert queue.songs == []
    assert queue.current_index == -1
    assert queue.active_song is None


def test_queue_play_next_and_add_to_queue():
    """Validates play_next and add_to_queue on empty and non-empty queues."""
    s1 = Song(title="S1", artist="A1", source="u1")
    s2 = Song(title="S2", artist="A2", source="u2")
    s3 = Song(title="S3", artist="A3", source="u3")
    q = QueueState()

    assert q.play_next(s1) == 0
    assert q.active_song == s1
    assert q.current_index == 0

    assert q.add_to_queue(s3) == 1
    assert q.play_next(s2) == 1
    assert q.songs == [s1, s2, s3]


def test_queue_remove_at_and_move_item():
    """Validates remove_at and move_item index consistency."""
    s1 = Song(title="S1", artist="A1", source="u1")
    s2 = Song(title="S2", artist="A2", source="u2")
    s3 = Song(title="S3", artist="A3", source="u3")
    q = QueueState()
    q.set_songs([s1, s2, s3], start_song=s2)
    q.select_track(1)

    assert q.move_item(2, 0) is True
    assert q.songs == [s3, s1, s2]
    assert q.current_index == 2
    assert q.active_song == s2

    # Out-of-bounds or same-index move is a safe no-op
    assert q.move_item(0, 0) is False
    assert q.move_item(-1, 1) is False
    assert q.move_item(0, 99) is False

    removed, active_changed = q.remove_at(0)
    assert removed == s3
    assert active_changed is False
    assert q.current_index == 1

    removed_active, active_changed = q.remove_at(1)
    assert removed_active == s2
    assert active_changed is True
    assert q.current_index == 0
    assert q.active_song == s1

    removed_last, active_changed = q.remove_at(0)
    assert removed_last == s1
    assert active_changed is True
    assert q.current_index == -1
    assert q.active_song is None


def test_queue_repeat_loops_current_track_and_shuffle_materializes():
    """Validates single-track repeat and materialized shuffle with unshuffle restoration."""
    songs = [Song(title=f"S{i}", artist="A", source=f"u{i}") for i in range(6)]
    q = QueueState()
    q.set_songs(songs, start_song=songs[1])
    q.select_track(1)

    assert q.get_next_index(is_repeating=True) == 1

    assert q.toggle_shuffle() is True
    assert q.songs[:2] == songs[:2]
    assert {s.source for s in q.songs} == {s.source for s in songs}
    assert q.get_next_index() == 2
    assert q.get_prev_index(current_time=0) == 0

    # Insert while shuffled, then unshuffle
    extra = Song(title="Extra", artist="A", source="u_extra")
    q.play_next(extra)
    assert q.toggle_shuffle() is False
    assert q.active_song == songs[1]
    assert q.songs[q.current_index] == songs[1]
    assert extra in q.songs


def test_queue_clear_upcoming():
    """Validates clear_upcoming keeps active song and removes following tracks."""
    songs = [Song(title=f"S{i}", artist="A", source=f"u{i}") for i in range(4)]
    q = QueueState()
    q.set_songs(songs, start_song=songs[1])
    q.select_track(1)

    q.clear_upcoming()
    assert q.songs == [songs[0], songs[1]]
    assert q.current_index == 1
    assert q.active_song == songs[1]
