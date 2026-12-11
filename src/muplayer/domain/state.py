import random

from pydantic import BaseModel, PrivateAttr

from muplayer.domain.models import Song


class QueueState(BaseModel):
    songs: list[Song] = []
    current_index: int = -1
    active_song: Song | None = None
    is_shuffling: bool = False
    is_repeating: bool = False
    _original_songs: list[Song] = PrivateAttr(default_factory=list)

    def _find_song_index(self, songs: list[Song], target: Song | None) -> int | None:
        if target is None:
            return None
        if target.id is not None:
            for idx, s in enumerate(songs):
                if s.id == target.id:
                    return idx
        if target.source:
            for idx, s in enumerate(songs):
                if s.source == target.source:
                    return idx
        try:
            return songs.index(target)
        except ValueError:
            return None

    def toggle_shuffle(self) -> bool:
        """Toggles shuffle mode, materializing or restoring queue order."""
        self.is_shuffling = not self.is_shuffling
        if self.is_shuffling:
            self._original_songs = list(self.songs)
            if len(self.songs) > 1 and self.current_index >= 0:
                head = self.songs[: self.current_index + 1]
                tail = self.songs[self.current_index + 1 :]
                random.shuffle(tail)
                self.songs = head + tail
        else:
            if self._original_songs:
                restored = list(self._original_songs)
                # Preserve tracks queued while shuffled that were not in the snapshot.
                snapshot_ids = {id(s) for s in restored}
                for song in self.songs:
                    if id(song) not in snapshot_ids:
                        restored.append(song)
                self.songs = restored
                self._original_songs = []
                if self.active_song is not None:
                    found = self._find_song_index(self.songs, self.active_song)
                    if found is not None:
                        self.current_index = found
        return self.is_shuffling

    def toggle_repeat(self) -> bool:
        """Toggles single-track repeat mode and returns new state."""
        self.is_repeating = not self.is_repeating
        return self.is_repeating

    def set_songs(self, songs: list[Song], start_song: Song | None = None) -> int:
        """Updates queue songs and returns the index of the selected starting song."""
        self.songs = list(songs)
        self._original_songs = []
        if start_song:
            found = self._find_song_index(self.songs, start_song)
            self.current_index = found if found is not None else 0
        else:
            self.current_index = 0 if self.songs else -1

        if self.is_shuffling and len(self.songs) > 1 and self.current_index >= 0:
            self._original_songs = list(self.songs)
            chosen = self.songs[self.current_index]
            others = [s for idx, s in enumerate(self.songs) if idx != self.current_index]
            random.shuffle(others)
            self.songs = [chosen, *others]
            self.current_index = 0

        return self.current_index

    def select_track(self, index: int) -> Song | None:
        """Validates and sets the active song at the specified index."""
        if not self.songs or not (0 <= index < len(self.songs)):
            self.active_song = None
            return None

        self.current_index = index
        self.active_song = self.songs[index]
        return self.active_song

    def play_next(self, song: Song) -> int:
        """Inserts a song immediately after the active track (or starts a new queue)."""
        if not self.songs or self.current_index < 0:
            self.songs = [song]
            self.current_index = 0
            self.active_song = song
            if self.is_shuffling:
                self._original_songs = [song]
            return 0

        insert_idx = self.current_index + 1
        self.songs.insert(insert_idx, song)
        if self.is_shuffling:
            self._original_songs.append(song)
        return insert_idx

    def add_to_queue(self, song: Song) -> int:
        """Appends a song to the end of the queue (or starts a new queue if empty)."""
        if not self.songs or self.current_index < 0:
            return self.play_next(song)

        self.songs.append(song)
        if self.is_shuffling:
            self._original_songs.append(song)
        return len(self.songs) - 1

    def remove_at(self, index: int) -> tuple[Song | None, bool]:
        """Removes the track at index. Returns (removed_song, active_track_changed)."""
        if not (0 <= index < len(self.songs)):
            return None, False

        removed = self.songs.pop(index)
        if self._original_songs:
            for idx, item in enumerate(self._original_songs):
                if item is removed or item == removed:
                    self._original_songs.pop(idx)
                    break

        if index < self.current_index:
            self.current_index -= 1
            return removed, False

        if index == self.current_index:
            if not self.songs:
                self.current_index = -1
                self.active_song = None
                return removed, True
            self.current_index = min(index, len(self.songs) - 1)
            self.active_song = self.songs[self.current_index]
            return removed, True

        return removed, False

    def move_item(self, from_index: int, to_index: int) -> bool:
        """Moves a track within the queue while keeping current_index aligned to active_song."""
        if not (0 <= from_index < len(self.songs)) or not (0 <= to_index < len(self.songs)):
            return False
        if from_index == to_index:
            return False

        item = self.songs.pop(from_index)
        self.songs.insert(to_index, item)

        if from_index == self.current_index:
            self.current_index = to_index
        elif from_index < self.current_index <= to_index:
            self.current_index -= 1
        elif to_index <= self.current_index < from_index:
            self.current_index += 1

        return True

    def clear_upcoming(self) -> None:
        """Removes all tracks after the active track."""
        if self.current_index < 0 or not self.songs:
            self.clear()
            return
        self.songs = self.songs[: self.current_index + 1]
        if self._original_songs:
            kept_ids = {id(s) for s in self.songs}
            self._original_songs = [s for s in self._original_songs if id(s) in kept_ids]

    def get_next_index(self, is_shuffling: bool | None = None, is_repeating: bool | None = None) -> int | None:
        """Calculates next track index (single-track repeat or linear materialized queue)."""
        if not self.songs:
            return None

        use_repeat = self.is_repeating if is_repeating is None else is_repeating
        if use_repeat:
            return self.current_index if self.current_index >= 0 else 0

        next_idx = self.current_index + 1
        if next_idx >= len(self.songs):
            return None

        return next_idx

    def get_prev_index(self, current_time: int = 0) -> int:
        """Returns previous track index considering elapsed playback time."""
        if current_time > 3 or self.current_index <= 0:
            return self.current_index
        return self.current_index - 1

    def clear(self) -> None:
        """Resets the queue state."""
        self.songs = []
        self._original_songs = []
        self.current_index = -1
        self.active_song = None
