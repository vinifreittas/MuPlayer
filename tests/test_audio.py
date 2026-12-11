from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from muplayer.infrastructure.mpv_player import MPVPlayerAdapter


def test_mpv_player_lazy_init_preloads_lib():
    """MPVPlayerAdapter does not instantiate mpv.MPV until .player is accessed."""
    mock_mpv_instance = MagicMock()
    mock_mpv_cls = MagicMock(return_value=mock_mpv_instance)

    with (
        patch("muplayer.infrastructure.mpv_player._preload_native_lib") as mock_preload,
        patch.dict("sys.modules", {"mpv": SimpleNamespace(MPV=mock_mpv_cls)}),
    ):
        adapter = MPVPlayerAdapter(lib_path="/fake/libs/libmpv.so.2")
        mock_preload.assert_not_called()
        mock_mpv_cls.assert_not_called()

        player = adapter.player
        assert player is mock_mpv_instance
        mock_preload.assert_called_once_with("/fake/libs/libmpv.so.2")
        mock_mpv_cls.assert_called_once_with(video=False, ytdl=False)


def test_mpv_player_volume_clamps_0_to_100():
    """volume setter clamps values to [0, 100] before delegating to mpv.MPV."""
    mock_mpv_instance = MagicMock()
    mock_mpv_cls = MagicMock(return_value=mock_mpv_instance)

    with (
        patch("muplayer.infrastructure.mpv_player._preload_native_lib"),
        patch.dict("sys.modules", {"mpv": SimpleNamespace(MPV=mock_mpv_cls)}),
    ):
        adapter = MPVPlayerAdapter(lib_path="/fake/libs/libmpv.so.2")
        adapter.volume = 150
        assert mock_mpv_instance.volume == 100

        adapter.volume = -10
        assert mock_mpv_instance.volume == 0

        adapter.volume = 42
        assert mock_mpv_instance.volume == 42


def test_mpv_player_init_failure_raises_runtime_error():
    """If libmpv preload or mpv.MPV fails, MPVPlayerAdapter raises RuntimeError."""
    with patch("muplayer.infrastructure.mpv_player._preload_native_lib", side_effect=OSError("missing lib")):
        adapter = MPVPlayerAdapter(lib_path="/fake/libs/libmpv.so.2")
        with pytest.raises(RuntimeError, match="Failed to initialize MPV audio player"):
            _ = adapter.player
