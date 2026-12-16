from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from muplayer.application.ports.config_port import ConfigPort
    from muplayer.domain.config import AppConfig


class ConfigService:
    """Application service for orchestrating user preferences and configuration side-effects."""

    def __init__(self, config_port: ConfigPort) -> None:
        self._config_port = config_port

    @property
    def config(self) -> AppConfig:
        """Return current application configuration."""
        return self._config_port.get()

    def update(self, **kwargs: Any) -> AppConfig:
        """Update configuration properties."""
        self._config_port.update(**kwargs)
        return self.config

    def update_volume(self, volume: int) -> int:
        """Update volume setting (clamped between 0 and 100)."""
        clamped_vol = max(0, min(volume, 100))
        self.update(volume=clamped_vol)
        return clamped_vol
