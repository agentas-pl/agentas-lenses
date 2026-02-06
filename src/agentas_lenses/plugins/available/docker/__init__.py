"""Docker monitoring plugin."""

from dataclasses import dataclass
from typing import Any

from rich.panel import Panel
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.widget import Widget
from textual.widgets import DataTable, Static

from ....ssh.client import SSHClient
from ...types import Plugin, PluginContext


@dataclass
class ContainerInfo:
    id: str
    name: str
    image: str
    status: str
    state: str
    cpu_percent: float
    memory_usage: str
    memory_limit: str
    memory_percent: float


class DockerContainerWidget(Vertical):
    """Interactive Docker container widget with DataTable and log viewer."""

    BINDINGS = [
        Binding("escape", "close_logs", "Close Logs", priority=True),
    ]

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._containers: list[dict[str, Any]] = []
        self._showing_logs = False
        self._ssh: SSHClient | None = None
        self._pending_data: dict[str, Any] | None = None
        self._mounted = False

    def compose(self) -> ComposeResult:
        table = DataTable(id="docker-table", cursor_type="row")
        table.add_columns("", "NAME", "IMAGE", "CPU", "MEM", "STATUS")
        yield table
        with VerticalScroll(id="docker-logs-scroll", can_focus=False):
            yield Static("", id="docker-logs")

    def on_mount(self) -> None:
        self._mounted = True
        logs_scroll = self.query_one("#docker-logs-scroll", VerticalScroll)
        logs_scroll.display = False
        # Apply pending data if any
        if self._pending_data is not None:
            self._apply_data(self._pending_data)
            self._pending_data = None

    def on_show(self) -> None:
        """Focus the table when widget becomes visible (tab switched)."""
        if self._mounted:
            table = self.query_one("#docker-table", DataTable)
            table.focus()

    def on_hide(self) -> None:
        """Close logs when tab is switched away."""
        if self._showing_logs:
            self.action_close_logs()

    def update_data(self, data: dict[str, Any] | None, error: str | None) -> None:
        """Update container data in the table."""
        if error or data is None or not data.get("available"):
            return

        if not self._mounted:
            # Store for later when mounted
            self._pending_data = data
            return

        self._apply_data(data)

    def _apply_data(self, data: dict[str, Any]) -> None:
        """Apply data to the table (must be mounted)."""
        self._containers = data.get("containers", [])
        table = self.query_one("#docker-table", DataTable)

        # Save cursor position
        saved_cursor = table.cursor_row

        # Clear and repopulate
        table.clear()

        for container in self._containers:
            state = container["state"]
            is_running = state == "running"

            # State icon
            if state == "running":
                icon = Text("●", style="#0db575")
            elif state == "paused":
                icon = Text("◐", style="yellow")
            elif state == "exited":
                icon = Text("○", style="red")
            else:
                icon = Text("?", style="dim")

            name = container["name"][:20]
            image = container["image"][:22]
            status = container["status"][:15]

            # CPU bar
            cpu_pct = container["cpu_percent"]
            cpu_filled = min(8, int(cpu_pct / 12.5))
            cpu_bar = "█" * cpu_filled + "░" * (8 - cpu_filled)

            mem = container["memory_usage"]

            table.add_row(
                icon,
                Text(name, style="white" if is_running else "dim"),
                Text(image, style="dim"),
                Text(cpu_bar, style="#0db575" if cpu_pct < 60 else "yellow"),
                Text(mem, style="cyan"),
                Text(status, style="#0db575" if is_running else "dim"),
                key=container["name"],
            )

        # Restore cursor position
        if saved_cursor is not None and saved_cursor < len(self._containers):
            table.move_cursor(row=saved_cursor)

    def set_ssh(self, ssh: SSHClient) -> None:
        """Set SSH client for log fetching."""
        self._ssh = ssh

    async def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection (Enter key) to view logs."""
        await self._view_logs_for_row(event.cursor_row)

    async def _view_logs_for_row(self, row_index: int) -> None:
        """View logs for container at given row index."""
        logs_widget = self.query_one("#docker-logs", Static)
        logs_scroll = self.query_one("#docker-logs-scroll", VerticalScroll)

        if row_index is None or not self._containers:
            return

        # Get container name from the containers list using cursor index
        if row_index >= len(self._containers):
            return
        container_name = self._containers[row_index]["name"]

        if self._ssh and self._ssh.connected:
            logs_widget.update(f"[dim]Fetching logs for {container_name}...[/dim]")
            logs_scroll.display = True

            try:
                logs = await self._ssh.exec(
                    f"docker logs --tail 30 {container_name} 2>&1"
                )
                log_content = f"[bold cyan]Logs: {container_name}[/bold cyan]\n\n{logs}"
                logs_widget.update(log_content)
                # Scroll to bottom
                logs_scroll.scroll_end(animate=False)
            except Exception as e:
                logs_widget.update(f"[red]Error fetching logs: {e}[/red]")
        else:
            logs_widget.update("[dim]SSH not connected[/dim]")
            logs_scroll.display = True

        self._showing_logs = True

    def action_close_logs(self) -> None:
        """Close the log viewer."""
        if self._showing_logs:
            logs_scroll = self.query_one("#docker-logs-scroll", VerticalScroll)
            logs_scroll.display = False
            self._showing_logs = False


class DockerPlugin(Plugin):
    """Docker container monitoring plugin."""

    id = "docker"
    name = "Docker"
    version = "1.0.0"
    description = "Monitor Docker containers"
    author = "Agentas Lenses"

    tab_label = "Docker"
    tab_shortcut = "2"
    tab_icon = "🐳"

    interval = 5

    css = """
    #docker-table {
        height: auto;
        max-height: 50%;
    }
    #docker-table > .datatable--cursor {
        background: #333333;
    }
    #docker-table:focus > .datatable--cursor {
        background: #0db575;
    }
    #docker-logs-scroll {
        height: 50%;
        margin-top: 1;
        border: solid cyan;
    }
    #docker-logs {
        height: auto;
    }
    """

    _widget: DockerContainerWidget | None = None
    _ssh: SSHClient | None = None

    async def on_connect(self, ssh: SSHClient, context: PluginContext) -> None:
        """Store SSH client for log fetching."""
        self._ssh = ssh
        if self._widget:
            self._widget.set_ssh(ssh)

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict[str, Any]:
        """Collect Docker container metrics."""
        # Check if Docker is available
        docker_check = await ssh.exec(
            "which docker 2>/dev/null && docker info 2>/dev/null | head -1"
        )
        if not docker_check.strip():
            return {
                "available": False,
                "containers": [],
                "error": "Docker not installed or not running",
            }

        # Get container list with stats
        ps_fmt = "{{.ID}}|{{.Names}}|{{.Image}}|{{.Status}}|{{.State}}"
        stats_fmt = "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}"

        ps_result = await ssh.exec(f"docker ps -a --format '{ps_fmt}'")
        stats_result = await ssh.exec(
            f"docker stats --no-stream --format '{stats_fmt}' 2>/dev/null"
        )

        # Parse container list
        containers_map: dict[str, dict[str, Any]] = {}
        for line in ps_result.strip().split("\n"):
            if not line.strip():
                continue
            parts = line.split("|")
            if len(parts) >= 5:
                name = parts[1]
                containers_map[name] = {
                    "id": parts[0][:12],
                    "name": name,
                    "image": parts[2],
                    "status": parts[3],
                    "state": parts[4],
                    "cpu_percent": 0.0,
                    "memory_usage": "0B",
                    "memory_limit": "0B",
                    "memory_percent": 0.0,
                }

        # Parse stats and merge
        for line in stats_result.strip().split("\n"):
            if not line.strip():
                continue
            parts = line.split("|")
            if len(parts) >= 4:
                name = parts[0]
                if name in containers_map:
                    try:
                        containers_map[name]["cpu_percent"] = float(
                            parts[1].rstrip("%")
                        )
                    except ValueError:
                        pass
                    mem_parts = parts[2].split(" / ")
                    if len(mem_parts) >= 2:
                        containers_map[name]["memory_usage"] = mem_parts[0].strip()
                        containers_map[name]["memory_limit"] = mem_parts[1].strip()
                    try:
                        containers_map[name]["memory_percent"] = float(
                            parts[3].rstrip("%")
                        )
                    except ValueError:
                        pass

        return {
            "available": True,
            "containers": list(containers_map.values()),
            "error": None,
        }

    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """Render Docker container status."""
        if error:
            return Static(f"[red]Error: {error}[/red]")
        if data is None:
            return Static("[blue]Docker: Loading...[/blue]")

        if not data.get("available"):
            return Static("[dim]Docker: Not available[/dim]")

        containers = data.get("containers", [])
        if not containers:
            content = "[dim]No containers found[/dim]"
            panel = Panel(
                content,
                border_style="magenta",
                title="[bold magenta]Docker[/bold magenta]",
                title_align="left",
                padding=(1, 2),
            )
            return Static(panel)

        # Create or update the interactive widget
        if self._widget is None:
            self._widget = DockerContainerWidget(id="docker-widget")
            if self._ssh:
                self._widget.set_ssh(self._ssh)

        self._widget.update_data(data, error)
        return self._widget


plugin = DockerPlugin()
