from unittest.mock import MagicMock, patch

import pytest
import yt_dlp

from muplayer.infrastructure.youtube import YouTubeMediaProvider


def _make_provider(js_runtime: dict | None = None):
    """Creates a YouTubeMediaProvider with mocked YoutubeDL instances."""
    runtime = js_runtime if js_runtime is not None else {"quickjs": {"path": "/usr/bin/qjs"}}
    with patch("muplayer.infrastructure.youtube.yt_dlp.YoutubeDL") as mock_ydl_cls:
        mock_ydl_cls.side_effect = [MagicMock(), MagicMock(), MagicMock()]
        provider = YouTubeMediaProvider(js_runtime=runtime)
    return provider, mock_ydl_cls


def test_fast_path_succeeds_without_js_fallback():
    provider, mock_ydl_cls = _make_provider(js_runtime={"quickjs": {"path": "/usr/bin/qjs"}})
    provider._extractor_ydl.extract_info.return_value = {"url": "https://example.com/fast.webm"}

    with patch("muplayer.infrastructure.youtube._is_stream_reachable", return_value=True):
        url = provider.extract_audio_url("https://youtube.com/watch?v=abc")

    assert url == "https://example.com/fast.webm"
    provider._extractor_ydl.extract_info.assert_called_once()
    provider._js_extractor_ydl.extract_info.assert_not_called()

    # Ensure no cookiesfrombrowser was passed to any YoutubeDL instance
    for call in mock_ydl_cls.call_args_list:
        assert "cookiesfrombrowser" not in call.args[0]


def test_falls_back_to_js_runtime_when_fast_url_is_unreachable():
    provider, _ = _make_provider(js_runtime={"quickjs": {"path": "/usr/bin/qjs"}})
    provider._extractor_ydl.extract_info.return_value = {"url": "https://example.com/403.webm"}
    provider._js_extractor_ydl.extract_info.return_value = {"url": "https://example.com/js.webm"}

    with patch("muplayer.infrastructure.youtube._is_stream_reachable", return_value=False):
        url = provider.extract_audio_url("https://youtube.com/watch?v=abc")

    assert url == "https://example.com/js.webm"
    provider._extractor_ydl.extract_info.assert_called_once()
    provider._js_extractor_ydl.extract_info.assert_called_once()


def test_falls_back_to_js_runtime_on_download_error():
    provider, _ = _make_provider(js_runtime={"quickjs": {"path": "/usr/bin/qjs"}})
    provider._extractor_ydl.extract_info.side_effect = yt_dlp.utils.DownloadError("boom")
    provider._js_extractor_ydl.extract_info.return_value = {"url": "https://example.com/js.webm"}

    url = provider.extract_audio_url("https://youtube.com/watch?v=abc")

    assert url == "https://example.com/js.webm"
    provider._extractor_ydl.extract_info.assert_called_once()
    provider._js_extractor_ydl.extract_info.assert_called_once()


def test_requires_js_runtime_on_init():
    with pytest.raises(ValueError, match="JavaScript runtime"):
        YouTubeMediaProvider(js_runtime={})
