"""Docker monitoring plugin."""

from dataclasses import dataclass
from typing import Any

from textual.widget import Widget
from textual.widgets import Static

from ...ssh.client import SSHClient
from ..types import Plugin, PluginContext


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

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict[str, Any]:
        """Collect Docker container metrics."""
        # Check if Docker is available
        docker_check = await ssh.exec("which docker 2>/dev/null && docker info 2>/dev/null | head -1")
        if not docker_check.strip():
            return {"available": False, "containers": [], "error": "Docker not installed or not running"}

        # Get container list with stats
        ps_cmd = "docker ps -a --format '{{.ID}}|{{.Names}}|{{.Image}}|{{.Status}}|{{.State}}'"
        stats_cmd = "docker stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}' 2>/dev/null"

        ps_result = await ssh.exec(ps_cmd)
        stats_result = await ssh.exec(stats_cmd)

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
                        containers_map[name]["cpu_percent"] = float(parts[1].rstrip("%"))
                    except ValueError:
                        pass
                    mem_parts = parts[2].split(" / ")
                    if len(mem_parts) >= 2:
                        containers_map[name]["memory_usage"] = mem_parts[0].strip()
                        containers_map[name]["memory_limit"] = mem_parts[1].strip()
                    try:
                        containers_map[name]["memory_percent"] = float(parts[3].rstrip("%"))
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
            return Static("[blue]Loading Docker containers...[/blue]")

        if not data.get("available"):
            return Static(f"[yellow]{data.get('error', 'Docker not available')}[/yellow]")

        containers = data.get("containers", [])
        if not containers:
            return Static("[dim]No containers found[/dim]")

        lines = []
        lines.append("[bold]Docker Containers[/bold]")
        lines.append("")

        # Header
        lines.append(f"{'NAME':<25} {'STATE':<10} {'CPU':>7} {'MEM':>7} {'IMAGE':<30}")
        lines.append("-" * 85)

        for container in containers:
            state = container["state"]
            state_color = "green" if state == "running" else "yellow" if state == "paused" else "red"

            name = container["name"][:24]
            image = container["image"][:29]
            cpu = f"{container['cpu_percent']:.1f}%"
            mem = f"{container['memory_percent']:.1f}%"

            lines.append(
                f"{name:<25} [{state_color}]{state:<10}[/{state_color}] {cpu:>7} {mem:>7} {image:<30}"
            )

        lines.append("")
        lines.append(f"[dim]Total: {len(containers)} containers[/dim]")

        return Static("\n".join(lines))


plugin = DockerPlugin()
