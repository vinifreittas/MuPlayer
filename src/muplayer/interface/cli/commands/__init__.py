import typer

from muplayer.interface.cli.commands.doctor import app as doctor_app
from muplayer.interface.cli.commands.log import app as log_app
from muplayer.interface.cli.commands.uninstall import app as uninstall_app
from muplayer.interface.cli.commands.update import app as update_app
from muplayer.interface.cli.commands.version import app as version_app


def register_commands(cli: typer.Typer) -> None:
    """Register all Typer subcommands with the main CLI."""
    cli.add_typer(version_app)
    cli.add_typer(doctor_app)
    cli.add_typer(log_app)
    cli.add_typer(uninstall_app)
    cli.add_typer(update_app)
