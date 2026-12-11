import os
import platform
import sys

import typer

from muplayer.infrastructure.system import (
    check_terminal_support,
    get_cache_dir,
    get_data_dir,
    get_libmpv_version,
    get_local_js_runtime,
    get_local_libmpv_path,
    get_log_dir,
    get_qjs_version,
    get_terminal_dimensions,
    get_version,
)

app = typer.Typer()


@app.command("doctor")
def doctor_cmd() -> None:
    """Run system diagnostics and display environment details."""
    from rich.console import Console
    from rich.table import Table

    console = Console()
    console.print("\n[bold cyan]=== MuPlayer System Doctor ===[/bold cyan]\n")

    # Table 1: System Info
    sys_table = Table(title="System Information", show_header=True, header_style="bold magenta")
    sys_table.add_column("Property", style="cyan")
    sys_table.add_column("Value", style="green")

    sys_table.add_row("MuPlayer Version", get_version())
    sys_table.add_row("Python Version", sys.version.split()[0])
    sys_table.add_row("OS / Platform", f"{platform.system()} {platform.release()} ({platform.machine()})")
    sys_table.add_row("Executable Path", sys.executable)
    console.print(sys_table)
    console.print()

    # Table 2: Terminal Environment
    term_table = Table(title="Terminal Environment", show_header=True, header_style="bold magenta")
    term_table.add_column("Check", style="cyan")
    term_table.add_column("Status", style="bold")
    term_table.add_column("Details", style="dim")

    is_stdin_tty = sys.stdin.isatty()
    term_table.add_row(
        "Interactive Input (stdin)",
        "[green]PASS[/green]" if is_stdin_tty else "[red]FAIL[/red]",
        "Connected to TTY" if is_stdin_tty else "Not attached to interactive TTY",
    )

    from rich.console import Console as _Console

    _console = _Console()
    is_stdout_tty = _console.is_terminal
    term_table.add_row(
        "Terminal Output (stdout)",
        "[green]PASS[/green]" if is_stdout_tty else "[red]FAIL[/red]",
        "Connected to terminal" if is_stdout_tty else "Not attached to terminal",
    )

    is_dumb = _console.is_dumb_terminal
    term_table.add_row(
        "Terminal Type",
        "[red]FAIL (Dumb)[/red]" if is_dumb else "[green]PASS[/green]",
        f"TERM={os.getenv('TERM', 'not set')}",
    )

    color_sys = _console.color_system
    term_table.add_row(
        "Color Support",
        "[green]PASS[/green]" if color_sys else "[red]FAIL[/red]",
        f"Detected: {color_sys}" if color_sys else "No color support detected",
    )

    cols, lines = get_terminal_dimensions()
    term_table.add_row(
        "Terminal Dimensions",
        "[green]INFO[/green]",
        f"{cols} columns x {lines} rows",
    )

    console.print(term_table)
    console.print()

    # Table 3: Audio Engine (Repo-Managed libmpv)
    eng_table = Table(title="Audio Playback Engine", show_header=True, header_style="bold magenta")
    eng_table.add_column("Engine", style="cyan")
    eng_table.add_column("Installed", style="bold")
    eng_table.add_column("Version / Path", style="dim")

    libmpv_path = get_local_libmpv_path()
    if libmpv_path:
        libmpv_ver = get_libmpv_version(libmpv_path)
        details = f"{libmpv_ver} ({libmpv_path})" if libmpv_ver else libmpv_path
        eng_table.add_row("LIBMPV", "[green]YES[/green]", details)
    else:
        eng_table.add_row("LIBMPV", "[red]NO[/red]", "Not found in MuPlayer libs directory")

    console.print(eng_table)
    console.print()

    # Table 4: Streaming & Extraction Environment (Repo-Managed qjs)
    js_table = Table(title="Streaming & JS Extractor Environment", show_header=True, header_style="bold magenta")
    js_table.add_column("Component", style="cyan")
    js_table.add_column("Status", style="bold")
    js_table.add_column("Details", style="dim")

    js_runtime = get_local_js_runtime()
    qjs_path = js_runtime["quickjs"]["path"] if js_runtime and "quickjs" in js_runtime else None
    if qjs_path:
        qjs_ver = get_qjs_version(qjs_path)
        js_details = f"{qjs_ver} ({qjs_path})" if qjs_ver else qjs_path
        js_table.add_row("QJS (QuickJS)", "[green]PASS[/green]", js_details)
    else:
        js_table.add_row(
            "QJS (QuickJS)",
            "[red]FAIL[/red]",
            "Not found in MuPlayer bin directory (run 'muplayer update' or installer)",
        )

    console.print(js_table)
    console.print()

    # Table 5: Paths & Data
    path_table = Table(title="Data & Storage Paths", show_header=True, header_style="bold magenta")
    path_table.add_column("Item", style="cyan")
    path_table.add_column("Path", style="dim")

    path_table.add_row("Data Directory", str(get_data_dir()))
    path_table.add_row("Config File", str(get_data_dir() / "config.json"))
    path_table.add_row("Database File", str(get_data_dir() / "app_data.db"))
    path_table.add_row("Logs Directory", str(get_log_dir()))
    path_table.add_row("Cache Directory", str(get_cache_dir()))
    console.print(path_table)
    console.print()

    # Summary
    is_term_ok, term_err = check_terminal_support()
    has_engine = libmpv_path is not None
    has_js = qjs_path is not None

    if is_term_ok and has_engine and has_js:
        console.print("[bold green]✓ Everything looks good! MuPlayer is ready to run.[/bold green]\n")
    else:
        console.print("[bold red]✗ System configuration issue detected:[/bold red]")
        if not has_engine:
            console.print(
                "  - Missing official 'libmpv' asset. Run 'muplayer update' or re-run the MuPlayer installer."
            )
        if not has_js:
            console.print("  - Missing official 'qjs' runtime. Run 'muplayer update' or re-run the MuPlayer installer.")
        if not is_term_ok:
            console.print(f"  - Terminal issue: {term_err}")
        console.print()
