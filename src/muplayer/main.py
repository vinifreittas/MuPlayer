import asyncio
import logging

import typer

from muplayer.interface.cli.commands import register_commands

cli = typer.Typer(
    name="muplayer",
    help="MuPlayer - A lightweight music app for terminal.",
    add_completion=False,
)
register_commands(cli)


def _fail(msg: str) -> None:
    """Print an error message and exit the application."""
    typer.secho(f"\nError: {msg}", fg="red", bold=True, err=True)
    raise typer.Exit(code=1)


def _validate_environment(libmpv_path: str | None, check_terminal, js_runtime: dict | None) -> None:
    """Run pre-flight checks for repo-managed libmpv, terminal, and qjs."""

    if not libmpv_path:
        _fail(
            "Official 'libmpv' library was not found in MuPlayer's libs directory.\n"
            "MuPlayer requires the repo-managed libmpv asset to play music.\n\n"
            "Run 'muplayer update' or re-run the installer to fetch official assets:\n"
            "  Linux/macOS: curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | bash\n"
            "  Windows:     irm https://vinifreittas.github.io/MuPlayer/install.ps1 | iex"
        )

    is_terminal_ok, terminal_error = check_terminal()
    if not is_terminal_ok:
        _fail(
            f"Terminal environment is not supported for Textual TUI.\n"
            f"Reason: {terminal_error}\n\n"
            "Please run MuPlayer inside a modern interactive terminal emulator."
        )

    if not js_runtime:
        _fail(
            "Official 'qjs' (QuickJS) runtime was not found in MuPlayer's bin directory.\n"
            "Required to extract YouTube audio stream URLs via yt-dlp.\n\n"
            "Run 'muplayer update' or re-run the installer to fetch official assets:\n"
            "  Linux/macOS: curl -fsSL https://vinifreittas.github.io/MuPlayer/install.sh | bash\n"
            "  Windows:     irm https://vinifreittas.github.io/MuPlayer/install.ps1 | iex"
        )


@cli.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
) -> None:
    """Main application launcher."""
    if ctx.invoked_subcommand is not None:
        return

    # Lazy-load dependencies to keep '--help' and CLI subcommands fast
    # 1. Environment Path Setup
    import contextlib
    import os

    import diskcache

    from muplayer.application.config_service import ConfigService
    from muplayer.application.library_service import LibraryService
    from muplayer.application.playback_service import PlaybackService
    from muplayer.application.search_service import SearchService
    from muplayer.infrastructure.config_manager import ConfigManager
    from muplayer.infrastructure.database import TortoiseStorageAdapter
    from muplayer.infrastructure.i18n import set_locale
    from muplayer.infrastructure.logging import setup_logging
    from muplayer.infrastructure.mpv_player import MPVPlayerAdapter
    from muplayer.infrastructure.system import (
        check_terminal_support,
        get_bin_dir,
        get_cache_dir,
        get_data_dir,
        get_libs_dir,
        get_local_js_runtime,
        get_local_libmpv_path,
        get_log_dir,
    )
    from muplayer.infrastructure.youtube import YouTubeMediaProvider
    from muplayer.interface.tui.app import MuPlayer

    bin_dir = str(get_bin_dir())
    if bin_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"

    if hasattr(os, "add_dll_directory"):
        libs_dir = get_libs_dir()
        if libs_dir.is_dir():
            with contextlib.suppress(Exception):
                os.add_dll_directory(str(libs_dir))

    # 2. Logging & Environment Validation
    setup_logging(log_dir=get_log_dir(), log_level=logging.DEBUG)
    libmpv_path = get_local_libmpv_path()
    js_runtime = get_local_js_runtime()
    _validate_environment(libmpv_path, check_terminal_support, js_runtime)

    # 2. Setup Configuration
    data_dir = get_data_dir()
    config_manager = ConfigManager(config_path=data_dir / "config.json")
    config_service = ConfigService(config_port=config_manager)
    set_locale(config_service.config.language)

    # 3. Bootstrapping & Resource Management
    audio_player = youtube_provider = storage = cache = None

    try:
        cache = diskcache.Cache(str(get_cache_dir()))
        storage = TortoiseStorageAdapter(db_path=data_dir / "app_data.db")
        audio_player = MPVPlayerAdapter(lib_path=libmpv_path)
        youtube_provider = YouTubeMediaProvider(js_runtime=js_runtime)

        app = MuPlayer(
            playback_service=PlaybackService(audio_player, youtube_provider, cache),
            library_service=LibraryService(storage),
            search_service=SearchService(youtube_provider, cache),
            config_service=config_service,
            cache=cache,
        )

        async def _run_app(app: MuPlayer, storage: TortoiseStorageAdapter) -> None:
            """Runs the TUI and DB lifecycle on a single shared asyncio event loop."""
            try:
                await storage.connect()
                with contextlib.suppress(asyncio.CancelledError, KeyboardInterrupt):
                    await app.run_async()
            finally:
                with contextlib.suppress(Exception):
                    await storage.disconnect()

        asyncio.run(_run_app(app, storage))

    except KeyboardInterrupt:
        typer.secho("\nMuPlayer session terminated by user.", fg="yellow")
        raise typer.Exit(code=0) from None
    except Exception as e:
        _fail(f"Fatal error starting MuPlayer: {e}")
    finally:
        if audio_player:
            audio_player.close()
        if youtube_provider:
            youtube_provider.close()
        if cache:
            cache.close()
        if storage and getattr(storage, "_is_connected", False):
            with contextlib.suppress(Exception):
                asyncio.run(storage.disconnect())


if __name__ == "__main__":
    cli()
