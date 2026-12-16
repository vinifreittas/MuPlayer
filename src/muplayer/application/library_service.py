from typing import Any

from muplayer.application.ports import StoragePort
from muplayer.domain import Playlist, Song


class LibraryService:
    """Orchestrates music library use cases and data persistence."""

    def __init__(self, storage: StoragePort) -> None:
        self.storage = storage

    async def connect(self) -> None:
        await self.storage.connect()

    async def disconnect(self) -> None:
        await self.storage.disconnect()

    async def get_playlists(self, limit: int = 50, offset: int = 0) -> list[Playlist]:
        """Retrieves all playlists with pagination."""
        return await self.storage.get_playlists(limit=limit, offset=offset)

    async def get_playlist_by_name(self, name: str) -> Playlist | None:
        """Retrieves a specific playlist by name."""
        if not name or not name.strip():
            return None
        return await self.storage.get_playlist_by_name(name.strip())

    async def create_playlist(self, name: str) -> tuple[bool, str, dict[str, Any], Playlist | None]:
        """Creates a new playlist if the name is valid and unused."""
        clean_name = name.strip() if name else ""
        if not clean_name:
            return False, "playlist_name_empty", {}, None

        existing = await self.storage.get_playlist_by_name(clean_name)
        if existing:
            return False, "playlist_already_exists", {"playlist": clean_name}, existing

        playlist = await self.storage.create_playlist(clean_name)
        if playlist:
            return True, "playlist_created", {"playlist": clean_name}, playlist
        return False, "playlist_create_failed", {"playlist": clean_name}, None

    async def delete_playlist(self, name: str) -> tuple[bool, str, dict[str, Any]]:
        """Deletes a playlist and its associations."""
        clean_name = name.strip() if name else ""
        if not clean_name:
            return False, "playlist_invalid_name", {}

        success = await self.storage.delete_playlist(clean_name)
        if success:
            return True, "playlist_deleted", {"playlist": clean_name}
        return False, "playlist_delete_failed", {"playlist": clean_name}

    async def add_song_to_playlist(self, playlist_name: str, song: Song) -> tuple[bool, str, dict[str, Any]]:
        """
        Adds a song to an existing playlist or creates one if it does not exist.

        Returns (success: bool, message_or_status: str).
        """
        clean_name = playlist_name.strip() if playlist_name else ""
        if not clean_name:
            return False, "playlist_invalid_name", {}

        existing = await self.storage.get_playlist_by_name(clean_name)
        if not existing:
            created = await self.storage.create_playlist(clean_name)
            if not created:
                return False, "playlist_create_failed", {"playlist": clean_name}
        elif existing.contains_song(song):
            return False, "song_already_in_playlist", {"playlist": clean_name}

        success = await self.storage.add_song_to_playlist(clean_name, song)
        if success:
            return True, "song_added_to_playlist", {"title": song.title, "playlist": clean_name}
        return False, "song_add_failed", {"playlist": clean_name}

    async def remove_song_from_playlist(self, playlist_name: str, song_index: int) -> tuple[bool, str, dict[str, Any]]:
        """
        Removes the song at the specified playlist index.

        Returns (success: bool, message_or_status: str).
        """
        clean_name = playlist_name.strip() if playlist_name else ""
        if not clean_name:
            return False, "playlist_invalid_name", {}

        success = await self.storage.remove_song_from_playlist(clean_name, song_index)
        if success:
            return True, "song_removed_from_playlist", {"playlist": clean_name}
        return False, "song_remove_failed", {"index": song_index, "playlist": clean_name}

    async def add_to_history(self, song: Song) -> None:
        await self.storage.add_to_history(song)

    async def get_history(self, limit: int = 50) -> list[Song]:
        return await self.storage.get_history(limit)
