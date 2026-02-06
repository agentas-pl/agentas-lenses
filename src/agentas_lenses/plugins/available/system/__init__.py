"""System monitoring plugin."""

from dataclasses import dataclass
from typing import Any

from rich.panel import Panel
from rich.text import Text
from textual.containers import Vertical, Horizontal, Grid
from textual.widget import Widget
from textual.widgets import Static

from ....ssh.client import SSHClient
from ...types import Plugin, PluginContext


@dataclass
class CpuInfo:
    usage: float
    cores: int


@dataclass
class MemoryInfo:
    total: int
    used: int
    free: int
    percent: float


@dataclass
class DiskInfo:
    filesystem: str
    mount: str
    total: int
    used: int
    percent: float


@dataclass
class NetworkInfo:
    interface: str
    rx_bytes: int
    tx_bytes: int


@dataclass
class ProcessInfo:
    pid: int
    name: str
    cpu: float
    memory: float


@dataclass
class SystemData:
    hostname: str
    uptime: str
    cpu: CpuInfo
    memory: MemoryInfo
    disks: list[DiskInfo]
    network: list[NetworkInfo]
    top_processes: list[ProcessInfo]


def parse_size(size_str: str) -> int:
    """Parse size string like '1.5G' to bytes."""
    size_str = size_str.strip().upper()
    if not size_str:
        return 0

    multipliers = {"K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}

    for suffix, mult in multipliers.items():
        if size_str.endswith(suffix):
            try:
                return int(float(size_str[:-1]) * mult)
            except ValueError:
                return 0

    try:
        return int(size_str)
    except ValueError:
        return 0


def format_bytes(bytes_val: int) -> str:
    """Format bytes to human readable string."""
    for unit in ["B", "K", "M", "G", "T"]:
        if abs(bytes_val) < 1024.0:
            return f"{bytes_val:.1f}{unit}"
        bytes_val = int(bytes_val / 1024)
    return f"{bytes_val:.1f}P"


class SystemPlugin(Plugin):
    """System metrics monitoring plugin."""

    id = "system"
    name = "System"
    version = "1.0.0"
    description = "Monitor CPU, memory, disk, and network"
    author = "Agentas Lenses"

    tab_label = "System"
    tab_shortcut = "1"
    tab_icon = "💻"

    interval = 2

    css = """
    #tab-system {
        background: #000000;
    }
    """

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict[str, Any]:
        """Collect system metrics."""
        # Collect all data in parallel
        hostname_cmd = "hostname"
        uptime_cmd = "uptime -p 2>/dev/null || uptime"
        cpu_cmd = "top -bn1 | grep 'Cpu(s)' | awk '{print $2}' && nproc"
        memory_cmd = "free -b | grep Mem"
        disk_cmd = "df -B1 --output=source,target,size,used,pcent 2>/dev/null | tail -n +2 | grep -E '^/dev/'"
        network_cmd = "cat /proc/net/dev | tail -n +3"
        process_cmd = "top -bn1 | awk 'NR>7 {print}' | head -3"

        results = await ssh.exec(
            f"{hostname_cmd}; echo '---SEPARATOR---'; "
            f"{uptime_cmd}; echo '---SEPARATOR---'; "
            f"{cpu_cmd}; echo '---SEPARATOR---'; "
            f"{memory_cmd}; echo '---SEPARATOR---'; "
            f"{disk_cmd}; echo '---SEPARATOR---'; "
            f"{network_cmd}; echo '---SEPARATOR---'; "
            f"{process_cmd}"
        )

        parts = results.split("---SEPARATOR---")
        if len(parts) < 7:
            raise ValueError("Incomplete system data received")

        hostname = parts[0].strip()
        uptime = parts[1].strip()

        # Parse CPU
        cpu_lines = parts[2].strip().split("\n")
        cpu_usage = float(cpu_lines[0]) if cpu_lines[0] else 0.0
        cpu_cores = int(cpu_lines[1]) if len(cpu_lines) > 1 else 1

        # Parse memory
        mem_parts = parts[3].strip().split()
        mem_total = int(mem_parts[1]) if len(mem_parts) > 1 else 0
        mem_used = int(mem_parts[2]) if len(mem_parts) > 2 else 0
        mem_free = int(mem_parts[3]) if len(mem_parts) > 3 else 0
        mem_percent = (mem_used / mem_total * 100) if mem_total > 0 else 0

        # Parse disks
        disks = []
        for line in parts[4].strip().split("\n"):
            if not line.strip():
                continue
            disk_parts = line.split()
            if len(disk_parts) >= 5:
                disks.append(DiskInfo(
                    filesystem=disk_parts[0],
                    mount=disk_parts[1],
                    total=int(disk_parts[2]),
                    used=int(disk_parts[3]),
                    percent=float(disk_parts[4].rstrip("%")),
                ))

        # Parse network
        network = []
        for line in parts[5].strip().split("\n"):
            if not line.strip():
                continue
            net_parts = line.split()
            if len(net_parts) >= 10:
                iface = net_parts[0].rstrip(":")
                if iface != "lo":
                    network.append(NetworkInfo(
                        interface=iface,
                        rx_bytes=int(net_parts[1]),
                        tx_bytes=int(net_parts[9]),
                    ))

        # Parse processes (top format: PID USER PR NI VIRT RES SHR S %CPU %MEM TIME+ COMMAND)
        processes = []
        for line in parts[6].strip().split("\n"):
            if not line.strip():
                continue
            proc_parts = line.split()
            if len(proc_parts) >= 12:
                try:
                    processes.append(ProcessInfo(
                        pid=int(proc_parts[0]),
                        name=proc_parts[11],
                        cpu=float(proc_parts[8]),
                        memory=float(proc_parts[9]),
                    ))
                except (ValueError, IndexError):
                    continue

        data = SystemData(
            hostname=hostname,
            uptime=uptime,
            cpu=CpuInfo(usage=cpu_usage, cores=cpu_cores),
            memory=MemoryInfo(
                total=mem_total,
                used=mem_used,
                free=mem_free,
                percent=mem_percent,
            ),
            disks=disks,
            network=network,
            top_processes=processes,
        )

        return {
            "hostname": data.hostname,
            "uptime": data.uptime,
            "cpu": {"usage": data.cpu.usage, "cores": data.cpu.cores},
            "memory": {
                "total": data.memory.total,
                "used": data.memory.used,
                "free": data.memory.free,
                "percent": data.memory.percent,
            },
            "disks": [
                {
                    "filesystem": d.filesystem,
                    "mount": d.mount,
                    "total": d.total,
                    "used": d.used,
                    "percent": d.percent,
                }
                for d in data.disks
            ],
            "network": [
                {"interface": n.interface, "rx_bytes": n.rx_bytes, "tx_bytes": n.tx_bytes}
                for n in data.network
            ],
            "top_processes": [
                {"pid": p.pid, "name": p.name, "cpu": p.cpu, "memory": p.memory}
                for p in data.top_processes
            ],
        }

    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """Render system metrics."""
        if error:
            return Static(f"[red]Error: {error}[/red]")
        if data is None:
            return Static("[blue]System: Loading...[/blue]")

        lines = []

        # CPU
        cpu = data["cpu"]
        cpu_color = "#0db575" if cpu["usage"] < 60 else "yellow" if cpu["usage"] < 80 else "red"
        filled = int(cpu["usage"] / 5)
        bar = f"[{cpu_color}]{'█' * filled}[/][#555555]{'░' * (20 - filled)}[/]"
        lines.append(f"[bold]CPU[/bold]          {bar} [{cpu_color}]{cpu['usage']:.1f}%[/]")
        lines.append("")

        # Memory
        mem = data["memory"]
        mem_color = "#0db575" if mem["percent"] < 60 else "yellow" if mem["percent"] < 80 else "red"
        filled = int(mem["percent"] / 5)
        bar = f"[{mem_color}]{'█' * filled}[/][#555555]{'░' * (20 - filled)}[/]"
        mem_info = f"[dim]{format_bytes(mem['used'])} / {format_bytes(mem['total'])}[/]"
        lines.append(f"[bold]Memory[/bold]       {bar} [{mem_color}]{mem['percent']:.1f}%[/]  {mem_info}")
        lines.append("")

        # Disks
        for disk in data["disks"][:3]:
            d_color = "#0db575" if disk["percent"] < 60 else "yellow" if disk["percent"] < 80 else "red"
            filled = int(disk["percent"] / 5)
            bar = f"[{d_color}]{'█' * filled}[/][#555555]{'░' * (20 - filled)}[/]"
            mount = disk["mount"][:10].ljust(10)
            lines.append(f"[bold]{mount}[/bold]   {bar} [{d_color}]{disk['percent']:.0f}%[/]")
            lines.append("")

        # Network
        if data["network"]:
            lines.append("[bold dim]Network:[/bold dim]")
            for net in data["network"][:2]:
                rx = format_bytes(net["rx_bytes"])
                tx = format_bytes(net["tx_bytes"])
                lines.append(f"  [dim]{net['interface']}:[/dim] [#0db575]↓{rx}[/] [dim]/[/] [red]↑{tx}[/]")
            lines.append("")

        # Top Processes
        if data["top_processes"]:
            lines.append("[bold dim]Top Processes:[/bold dim]   [dim]CPU     MEM     COMMAND[/dim]")
            for proc in data["top_processes"]:
                name = proc["name"][:20]
                lines.append(f"  [yellow]{proc['cpu']:5.1f}%[/yellow]   [cyan]{proc['memory']:5.1f}%[/cyan]   [white]{name}[/white]")

        content = "\n".join(lines)
        title = f"[bold #0db575]System[/bold #0db575] [dim]{data['hostname']}[/dim]"
        subtitle = f"[dim]{data['uptime']}[/dim]"
        panel = Panel(content, border_style="#0db575", title=title, subtitle=subtitle, title_align="left", padding=(1, 2))
        return Static(panel)


plugin = SystemPlugin()
