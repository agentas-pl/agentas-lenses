"""Application logs plugin."""

from typing import Any

from textual.widget import Widget
from textual.widgets import Static

from ..types import Plugin, PluginContext


class LogsPlugin(Plugin):
    """Application event log display plugin."""

    id = "logs"
    name = "Logs"
    version = "1.0.0"
    description = "View application event logs"
    author = "Agentas Lenses"

    tab_label = "Logs"
    tab_shortcut = "3"
    tab_icon = "📋"

    interval = 60  # Logs are pushed, not pulled

    _registry: Any = None  # Set by the app

    async def collect(self, ssh: Any, context: PluginContext) -> dict[str, Any]:
        """Logs are not collected via SSH, they come from the registry."""
        return {}

    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """Render application logs."""
        if self._registry is None:
            return Static("[dim]Log system not initialized[/dim]")

        logs = self._registry.logs
        if not logs:
            return Static("[dim]No log entries[/dim]")

        lines = []
        lines.append("[bold]Application Logs[/bold]")
        lines.append("")

        # Show last 15 entries
        for entry in logs[-15:]:
            timestamp = entry.timestamp.strftime("%H:%M:%S")
            level = entry.level.upper()

            if level == "ERROR":
                level_color = "red"
            elif level == "WARN":
                level_color = "yellow"
            else:
                level_color = "blue"

            source = entry.source[:15]
            message = entry.message[:60]

            lines.append(
                f"[dim]{timestamp}[/dim] [{level_color}]{level:<5}[/{level_color}] "
                f"[cyan]{source:<15}[/cyan] {message}"
            )

        return Static("\n".join(lines))


plugin = LogsPlugin()
