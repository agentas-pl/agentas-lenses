"""Application logs plugin."""

from typing import Any

from rich.panel import Panel
from textual.widget import Widget
from textual.widgets import Static

from ...types import Plugin, PluginContext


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

    css = """
    #tab-logs {
        background: #000000;
    }
    """

    def __init__(self) -> None:
        self._context: PluginContext | None = None

    async def on_init(self, context: PluginContext) -> None:
        """Store context for later log access."""
        self._context = context

    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """Render application logs."""
        logs = self._context.get_logs() if self._context else []

        lines = []

        if not logs:
            lines.append("[dim]No log entries yet[/dim]")
        else:
            # Show last 15 entries
            for entry in logs[-15:]:
                timestamp = entry.timestamp.strftime("%H:%M:%S")
                level = entry.level.upper()

                if level == "ERROR":
                    level_color = "red"
                    level_icon = "✗"
                elif level == "WARN":
                    level_color = "yellow"
                    level_icon = "!"
                else:
                    level_color = "blue"
                    level_icon = "●"

                source = entry.source[:12]
                message = entry.message[:55]

                lines.append(
                    f"[dim]{timestamp}[/dim] [{level_color}]{level_icon}[/{level_color}] "
                    f"[cyan]{source:<12}[/cyan] [white]{message}[/white]"
                )

        panel = Panel(
            "\n".join(lines),
            title=f"[bold #0db575]Application Logs[/bold #0db575] [dim]({len(logs)})[/dim]",
            title_align="left",
            border_style="#0db575",
            padding=(0, 1),
        )
        return Static(panel)


plugin = LogsPlugin()
