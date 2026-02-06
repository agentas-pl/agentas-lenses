"""CLI entry point for Agentas Lenses."""

import asyncio
import sys
from pathlib import Path

import click

from .app import AgentasLensesApp
from .config import load_config


@click.command()
@click.option("--host", "-h", help="Remote host to connect to")
@click.option("--user", "-u", help="SSH username")
@click.option("--key", "-k", type=click.Path(exists=True), help="Path to SSH private key")
@click.option("--port", "-p", default=22, help="SSH port")
@click.option("--interval", "-i", default=2, help="Default collection interval in seconds")
@click.option("--password", is_flag=True, help="Use password authentication")
@click.option("--dev", is_flag=True, help="Enable dev mode (CSS hot reload with Ctrl+R)")
@click.version_option()
def main(
    host: str | None,
    user: str | None,
    key: str | None,
    port: int,
    interval: int,
    password: bool,
    dev: bool,
) -> None:
    """Agentas Lenses - SSH-based observability framework.

    Connect to remote Linux systems and monitor them in real-time.
    """
    config = load_config()

    # CLI args override config
    if host:
        config.default_host = host
    if user:
        config.default_user = user
    if key:
        config.default_key = Path(key)
    if port != 22:
        config.default_port = port
    if interval != 2:
        config.interval = interval

    # Validate we have minimum requirements
    if not config.default_host:
        click.echo("Error: No host specified. Use --host or set default_host in config.", err=True)
        sys.exit(1)

    if not config.default_user:
        click.echo("Error: No user specified. Use --user or set default_user in config.", err=True)
        sys.exit(1)

    if dev:
        # Dev mode: must be set before app creation
        import os
        os.environ["TEXTUAL"] = "devtools"

    app = AgentasLensesApp(config=config, use_password=password)
    app.run()


if __name__ == "__main__":
    main()
