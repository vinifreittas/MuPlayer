import logging
import time
import urllib.error
import urllib.request
from typing import Any

import yt_dlp

from muplayer.application.ports import MediaPort, SearchPort
from muplayer.domain import Song

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BASE_DELAY = 1.0
STREAM_PROBE_TIMEOUT = 5

YTDL_BASE_OPTS: dict[str, Any] = {
    "quiet": True,
    "no_warnings": True,
    "noprogress": True,
    "source_address": "0.0.0.0",
    "skip_download": True,
}


def _is_stream_reachable(url: str, http_headers: dict[str, Any] | None = None) -> bool:
    """Probes the extracted stream URL with a 1-byte Range request to catch 403/blocked URLs early."""
    headers: dict[str, str] = {"Range": "bytes=0-0"}
    if http_headers:
        for key, value in http_headers.items():
            if key.lower() in ("user-agent", "referer", "accept", "accept-language") and isinstance(value, str):
                headers[key] = value

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=STREAM_PROBE_TIMEOUT) as resp:
            return 200 <= resp.status < 400
    except urllib.error.HTTPError as e:
        logger.warning("Stream probe returned HTTP %d for extracted URL.", e.code)
        return False
    except Exception as e:
        logger.warning("Stream probe failed (%s); treating URL as unreachable.", e)
        return False


class YouTubeMediaProvider(SearchPort, MediaPort):
    """Handles YouTube interactions (catalog search and audio stream extraction) via persistent yt-dlp instances."""

    def __init__(
        self,
        js_runtime: dict[str, dict],
        base_opts: dict[str, Any] | None = None,
    ) -> None:
        if not js_runtime:
            raise ValueError(
                "A valid JavaScript runtime (quickjs, node, deno, or bun) is required for YouTubeMediaProvider."
            )

        self.base_opts = base_opts or YTDL_BASE_OPTS

        search_opts = {
            **self.base_opts,
            "extract_flat": "in_playlist",
        }

        fast_extractor_opts = {
            **self.base_opts,
            "format": "bestaudio/best",
            "noplaylist": True,
        }

        self._search_ydl = yt_dlp.YoutubeDL(search_opts)
        self._extractor_ydl = yt_dlp.YoutubeDL(fast_extractor_opts)
        self._js_extractor_ydl = yt_dlp.YoutubeDL({**fast_extractor_opts, "js_runtimes": js_runtime})
        logger.debug("YouTubeMediaProvider initialized with fast and JS fallback YoutubeDL instances.")

    def close(self) -> None:
        """Closes and cleans up resources held by the yt-dlp instances."""
        for ydl in (self._search_ydl, self._extractor_ydl, self._js_extractor_ydl):
            if ydl is None:
                continue
            try:
                ydl.close()
            except Exception as e:
                logger.warning(f"Error closing YoutubeDL instance: {e}")
        logger.debug("YouTubeMediaProvider closed cleanly.")

    def search(self, query: str, limit: int = 15) -> list[Song]:
        """Search for songs on YouTube using the lightweight search instance."""
        logger.info(f"Searching for '{query}' (limit={limit})")
        search_query = f"ytsearch{limit}:{query}"

        try:
            info = self._search_ydl.extract_info(search_query, download=False) or {}
            entries = info.get("entries", [])
            logger.info(f"Found {len(entries)} results for '{query}'")

            return [
                Song(
                    title=e.get("title", "Unknown Track"),
                    artist=e.get("uploader") or e.get("artist") or "Unknown Artist",
                    album="YouTube Audio",
                    duration=int(float(e.get("duration") or 0)),
                    source=e.get("url") or e.get("webpage_url"),
                )
                for e in entries
                if e
            ]
        except Exception as e:
            logger.error("Unexpected YouTube search error for query '%s': %s", query, e, exc_info=True)
            return []

    def _extract_with_ydl(
        self,
        ydl: yt_dlp.YoutubeDL,
        video_url: str,
        *,
        max_attempts: int = 1,
        verify_stream: bool = False,
    ) -> str | None:
        """Attempts to extract a playable audio stream URL using a specific YoutubeDL instance."""
        last_exception: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                info = ydl.extract_info(video_url, download=False)
                url = info.get("url") if info else None
                if not url:
                    logger.warning(
                        "yt-dlp returned no URL for '%s' (info was %s) on attempt %d/%d.",
                        video_url,
                        "None" if info is None else "present but missing 'url' key",
                        attempt,
                        max_attempts,
                    )
                    continue

                if verify_stream and not _is_stream_reachable(url, info.get("http_headers")):
                    logger.warning("Extracted URL for '%s' failed reachability probe.", video_url)
                    return None

                logger.debug("Audio URL extracted successfully (attempt %d/%d).", attempt, max_attempts)
                return url

            except yt_dlp.utils.DownloadError as e:
                last_exception = e
                logger.warning("yt-dlp DownloadError on attempt %d/%d: %s", attempt, max_attempts, e)
                if attempt < max_attempts:
                    delay = RETRY_BASE_DELAY * attempt
                    logger.debug("Retrying audio URL extraction in %.1fs...", delay)
                    time.sleep(delay)
            except Exception as e:
                logger.error("Non-retriable error extracting audio URL for '%s': %s", video_url, e, exc_info=True)
                return None

        if last_exception is not None:
            logger.debug("Exhausted %d attempt(s) for '%s'.", max_attempts, video_url)
        return None

    def extract_audio_url(self, video_url: str) -> str | None:
        """Extracts a direct audio stream URL: fast path without JS runtime first, falling back to JS runtime."""
        logger.info(f"Extracting audio URL for: {video_url}")

        # 1. Fast path: no JS runtime (~2s), verified with a lightweight Range probe
        url = self._extract_with_ydl(
            self._extractor_ydl,
            video_url,
            max_attempts=1,
            verify_stream=True,
        )
        if url:
            return url

        # 2. Fallback path: use JS runtime (e.g. for tracks that return 403 on non-JS clients)
        logger.info("Fast extraction failed or returned unreachable stream; falling back to JS runtime.")
        url = self._extract_with_ydl(
            self._js_extractor_ydl,
            video_url,
            max_attempts=MAX_RETRIES,
            verify_stream=False,
        )
        if url:
            return url

        logger.error("Failed to extract audio URL for '%s'.", video_url)
        return None
