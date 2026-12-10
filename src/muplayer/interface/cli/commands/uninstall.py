from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel

from muplayer.infrastructure.system import (
    get_bin_dir,
    get_cache_dir,
    get_data_dir,
    get_libs_dir,
    get_log_dir,
    get_uninstall_targets,
    perform_uninstall,
)

app = typer.Typer()
_console = Console()


def _render_installation_summary() -> None:
    """Display the Rich header banner and detected MuPlayer installation paths."""
    _console.print()
    _console.print(
        Panel.fit(
            "[bold cyan]♪ MuPlayer Uninstaller[/bold cyan]",
            border_style="cyan",
            padding=(0, 6),
        )
    )
    _console.print()

    data_dir = get_data_dir(create=False)
    bin_dir = get_bin_dir(create=False)
    libs_dir = get_libs_dir(create=False)
    cache_dir = get_cache_dir(create=False)
    log_dir = get_log_dir(create=False)

    engines = [str(p) for p in (bin_dir, libs_dir) if p.exists()]
    config_file = data_dir / "config.json"
    db_file = data_dir / "app_data.db"

    def _fmt(path: Path) -> str:
        return str(path) if path.exists() else f"[dim]{path} (not found)[/dim]"

    _console.print("[bold cyan]Current Installation:[/bold cyan]")
    _console.print("  [dim]Package:[/dim]  uv tool (muplayer)")
    _console.print(f"  [dim]Engines:[/dim]  {', '.join(engines) if engines else '[dim]none[/dim]'}")
    _console.print(f"  [dim]Config:[/dim]   {_fmt(config_file)}")
    _console.print(f"  [dim]Database:[/dim] {_fmt(db_file)}")
    _console.print(f"  [dim]Cache:[/dim]    {_fmt(cache_dir)}")
    _console.print(f"  [dim]Logs:[/dim]     {_fmt(log_dir)}")
    _console.print()


def _prompt_uninstall_mode() -> bool:
    """Render numbered uninstall options [1/2/3] and return full_clean bool."""
    _console.print("[bold yellow]Uninstall Options:[/bold yellow]\n")
    _console.print(
        "  1) [bold green]Keep data[/bold green] - Remove app, engines, and cache; keep database, playlists, and config\n"
        "     [dim](Recommended - you can reinstall later with your settings intact)[/dim]\n"
    )
    _console.print(
        "  2) [bold red]Full uninstall[/bold red] - Remove everything including all data\n"
        "     [dim](Warning: This deletes your database, playlists, logs, and config permanently)[/dim]\n"
    )
    _console.print("  3) [bold cyan]Cancel[/bold cyan] - Don't uninstall\n")

    while True:
        choice = typer.prompt("Select option [1/2/3]", default="3", show_default=False).strip()
        if choice == "1":
            return False
        if choice == "2":
            return True
        if choice == "3":
            _console.print("[dim]Uninstallation cancelled.[/dim]")
            raise typer.Exit()
        _console.print("[red]Invalid option. Please enter 1, 2, or 3.[/red]")


@app.command("uninstall")
def uninstall_cmd(
    keep_data: Annotated[
        bool,
        typer.Option(
            "--keep-data",
            help="Remove MuPlayer and downloaded engines/cache while preserving database, playlists, and config.",
        ),
    ] = False,
    full: Annotated[
        bool,
        typer.Option(
            "--full",
            "--purge",
            help="Complete cleanup: remove MuPlayer, downloaded engines, cache, logs, database, and config.",
        ),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Skip confirmation prompts.",
        ),
    ] = False,
) -> None:
    """Uninstall MuPlayer, either keeping user data or performing a complete cleanup."""
    if keep_data and full:
        _console.print("[red]Cannot use --keep-data and --full/--purge together.[/red]")
        raise typer.Exit(code=1)

    _render_installation_summary()

    if full:
        full_clean = True
    elif keep_data or yes:
        full_clean = False
    else:
        full_clean = _prompt_uninstall_mode()

    if not yes and (keep_data or full):
        to_remove, _ = get_uninstall_targets(full_clean=full_clean)
        action = "permanently delete ALL data and uninstall" if full_clean else "uninstall while keeping user data"
        if to_remove:
            _console.print("[dim]Will remove:[/dim] " + ", ".join(str(p) for p in to_remove))
        if not typer.confirm(f"Proceed to {action}?", default=False):
            _console.print("[dim]Uninstallation cancelled.[/dim]")
            raise typer.Exit()
    elif (
        not yes
        and full_clean
        and not typer.confirm(
            "Confirm full uninstall (this permanently deletes database, playlists, and config)?",
            default=False,
        )
    ):
        _console.print("[dim]Uninstallation cancelled.[/dim]")
        raise typer.Exit()

    _console.print()
    result = perform_uninstall(full_clean=full_clean)

    for path in result.removed_paths:
        _console.print(f"[green]✓ Removed:[/green] {path}")

    if result.tool_uninstalled:
        _console.print(f"[green]✓ {result.tool_message}[/green]")
    else:
        _console.print(f"[yellow]! {result.tool_message}[/yellow]")

    if result.kept_paths:
        _console.print("\n[cyan]Preserved user data:[/cyan]")
        for path in result.kept_paths:
            _console.print(f"  • {path}")

    if result.errors:
        for err in result.errors:
            if err != result.tool_message:
                _console.print(f"[red]✗ {err}[/red]")
        raise typer.Exit(code=1)

    _console.print("\n[bold green]MuPlayer uninstalled successfully.[/bold green]")
