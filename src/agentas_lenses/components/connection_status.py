"""Connection status indicator widget."""

from textual.reactive import reactive
from textual.widgets import Static


class ConnectionStatus(Static):
    """Shows the current SSH connection status."""

    status = reactive("disconnected")
    host = reactive("")
    error_message = reactive("")

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._spinner_frame = 0
        self._spinner_chars = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def on_mount(self) -> None:
        """Start the spinner animation."""
        self.set_interval(0.1, self._update_spinner)

    def _update_spinner(self) -> None:
        """Update spinner animation frame."""
        if self.status == "connecting":
            self._spinner_frame = (self._spinner_frame + 1) % len(self._spinner_chars)
            self._render_status()

    def watch_status(self, status: str) -> None:
        """React to status changes."""
        self._render_status()

    def watch_host(self, host: str) -> None:
        """React to host changes."""
        self._render_status()

    def watch_error_message(self, error: str) -> None:
        """React to error changes."""
        self._render_status()

    def _render_status(self) -> None:
        """Render the status indicator."""
        if self.status == "connected":
            self.update(f"[#0db575]●[/] Connected to [bold cyan]{self.host}[/bold cyan]")
        elif self.status == "connecting":
            spinner = self._spinner_chars[self._spinner_frame]
            self.update(f"[yellow]{spinner}[/yellow] Connecting to [cyan]{self.host}[/cyan]...")
        elif self.status == "error":
            self.update(f"[red]✗[/red] [red]Error: {self.error_message}[/red]")
        else:
            self.update("[dim]○ Disconnected[/dim]")
