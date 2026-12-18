from __future__ import annotations

import ctypes
import logging
import os
from pathlib import Path
from typing import Any

from muplayer.application.ports import AudioPort

logger = logging.getLogger(__name__)

# Cap libmpv's demuxer cache for audio-only streaming (defaults are 150 MiB
# forward + 50 MiB backward + 1000h cache-secs, which lets long tracks fill RAM).
_MPV_BASE_OPTIONS: dict[str, Any] = {
    "video": False,
    "demuxer_max_bytes": "4MiB",
    "demuxer_max_back_bytes": "0",
    "cache_secs": 30,
    "demuxer_donate_buffer": False,
}


def _preload_native_lib(lib_path: str) -> None:
    """Pre-loads libmpv so that python-mpv finds it without system PATH lookup."""
    p = Path(lib_path)
    if p.is_absolute() and p.parent.is_dir():
        lib_dir = str(p.parent)
        if lib_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = f"{lib_dir}{os.pathsep}{os.environ.get('PATH', '')}"
    ctypes.CDLL(lib_path)


class MPVPlayerAdapter(AudioPort):
    """Handles core audio playback features directly via python-mpv."""

    def __init__(self, lib_path: str | None = None) -> None:
        self._lib_path = lib_path
        self._player: Any = None
        logger.debug("MPVPlayerAdapter instantiated (lazy loading active).")

    @property
    def player(self) -> Any:
        """Lazy initialization of the underlying mpv.MPV instance."""
        if self._player is None:
            self._player = self._init_mpv()
        return self._player

    def _init_mpv(self) -> Any:
        """Preloads libmpv (if provided) and instantiates mpv.MPV."""
        try:
            if self._lib_path:
                _preload_native_lib(self._lib_path)
            import mpv

            try:
                instance = mpv.MPV(**_MPV_BASE_OPTIONS, ytdl=False)
                logger.debug("MPV player initialized (ytdl=False, capped demuxer cache).")
            except AttributeError:
                instance = mpv.MPV(**_MPV_BASE_OPTIONS)
                logger.debug("MPV player initialized (minimal build without Lua/ytdl_hook, capped demuxer cache).")
            return instance
        except Exception as e:
            raise RuntimeError(f"Failed to initialize MPV audio player: {e}") from e

    @property
    def volume(self) -> int:
        return int(self.player.volume or 0)

    @volume.setter
    def volume(self, value: int) -> None:
        clamped_value = max(0, min(100, value))
        logger.debug("Setting volume to %d.", clamped_value)
        self.player.volume = clamped_value

    @property
    def is_paused(self) -> bool:
        return bool(self.player.pause)

    @is_paused.setter
    def is_paused(self, value: bool) -> None:
        current = bool(self.player.pause)
        logger.debug("MPVPlayerAdapter.is_paused: %s → %s", current, value)
        self.player.pause = value

    def play(self, source: str, user_agent: str | None = None) -> bool:
        if not source:
            logger.warning("Attempted to play an empty audio source.")
            return False
        try:
            # Unset pause BEFORE calling play() to avoid MPV race condition:
            # mpv loads the new file preserving the current pause state asynchronously,
            # so setting pause=False after play() risks the file initializing in paused mode.
            self.is_paused = False
            if user_agent:
                try:
                    self.player["user-agent"] = user_agent
                except Exception as e:
                    logger.warning("Failed to set User-Agent on MPV player: %s", e)
            self.player.play(source)
            logger.debug("MPVPlayerAdapter.play(): is_paused after play() = %s", bool(self.player.pause))
            return True
        except Exception as e:
            logger.error("Player error while trying to play source: %s", e, exc_info=True)
            return False

    def get_position(self) -> int:
        """Returns the current playback position in seconds via MPV's time_pos property."""
        if self._player is None:
            return 0
        try:
            pos = self._player.time_pos
            return int(pos) if pos is not None else 0
        except Exception:
            return 0

    def pause(self) -> None:
        logger.debug("Pausing player. (is_paused before: %s)", bool(self.player.pause))
        self.is_paused = True

    def resume(self) -> None:
        logger.debug("Resuming player. (is_paused before: %s)", bool(self.player.pause))
        self.is_paused = False

    def close(self) -> None:
        if self._player is not None:
            try:
                self._player.terminate()
                logger.debug("MPVPlayerAdapter terminated successfully.")
            except Exception as e:
                logger.warning("Failed to cleanly terminate MPV player: %s", e)
            finally:
                self._player = None
