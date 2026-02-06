"""
Example Plugin for Agentas Lenses

This is a template for creating custom monitoring plugins.
Copy this file to ~/.config/agentas-lenses/plugins/ and modify as needed.

Usage:
    1. Copy to ~/.config/agentas-lenses/plugins/my_plugin.py
    2. Add "my_plugin" to the plugins list in config.json
    3. Run agentas-lenses
"""

from typing import Any

from textual.widget import Widget
from textual.widgets import Static

# Import the plugin base class and types
# When installed: from agentas_lenses.plugins.types import Plugin, PluginContext
# When developing locally, adjust the import path as needed
try:
    from agentas_lenses.plugins.types import Plugin, PluginContext
    from agentas_lenses.ssh.client import SSHClient
except ImportError:
    # For standalone development/testing
    from typing import Protocol

    class SSHClient(Protocol):
        async def exec(self, command: str, timeout: float = 30.0) -> str: ...

    class PluginContext:
        config: dict
        def log(self, level: str, message: str) -> None: ...
        def get_state(self) -> dict: ...
        def set_state(self, key: str, value: Any) -> None: ...

    class Plugin:
        id: str
        name: str
        version: str
        description: str = ""
        author: str = ""
        tab_label: str | None = None
        tab_shortcut: str | None = None
        interval: int = 5

        async def on_init(self, context: PluginContext) -> None: ...
        async def on_connect(self, ssh: SSHClient, context: PluginContext) -> None: ...
        async def on_disconnect(self, context: PluginContext) -> None: ...
        async def collect(self, ssh: SSHClient, context: PluginContext) -> dict: ...
        def render(self, data: dict | None, error: str | None) -> Widget: ...


class ExamplePlugin(Plugin):
    """
    Example plugin that monitors system load average.

    This demonstrates:
    - Plugin metadata (id, name, version, etc.)
    - Tab configuration
    - Data collection via SSH
    - State management
    - Error handling
    - UI rendering with Rich markup
    """

    # Required: Unique plugin identifier
    id = "example"

    # Required: Human-readable name
    name = "Example Plugin"

    # Required: Semantic version
    version = "1.0.0"

    # Optional: Plugin description
    description = "Monitors system load average as an example"

    # Optional: Author information
    author = "Your Name"

    # Tab configuration (optional - remove for headless plugins)
    tab_label = "Example"
    tab_shortcut = "e"  # Press 'e' to switch to this tab

    # Collection interval in seconds
    interval = 3

    async def on_init(self, context: PluginContext) -> None:
        """
        Called once when the plugin is initialized.

        Use this for one-time setup like:
        - Reading configuration
        - Initializing state
        - Setting up resources
        """
        context.log("info", "Example plugin initialized")

        # Example: Read custom configuration
        self.threshold = context.config.get("load_threshold", 1.0)

        # Example: Initialize state
        context.set_state("sample_count", 0)

    async def on_connect(self, ssh: SSHClient, context: PluginContext) -> None:
        """
        Called when SSH connection is established.

        Use this for:
        - Verifying remote host capabilities
        - Initial data fetch
        - Setting up remote resources
        """
        # Example: Check if we can read load average
        try:
            result = await ssh.exec("cat /proc/loadavg")
            context.log("info", f"Load average available: {result.strip()}")
        except Exception as e:
            context.log("warn", f"Could not read load average: {e}")

    async def on_disconnect(self, context: PluginContext) -> None:
        """
        Called when SSH connection is lost.

        Use this for cleanup that requires connection state.
        """
        context.log("info", "Example plugin disconnected")

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict[str, Any]:
        """
        Collect data from the remote host.

        This method is called at the configured interval.
        Return a dictionary with the collected data.

        Raises:
            Exception: Any exception will be caught and shown as an error
        """
        # Increment sample count in state
        count = context.get_state().get("sample_count", 0) + 1
        context.set_state("sample_count", count)

        # Fetch load average
        result = await ssh.exec("cat /proc/loadavg")
        parts = result.strip().split()

        if len(parts) < 3:
            raise ValueError("Invalid load average format")

        load_1 = float(parts[0])
        load_5 = float(parts[1])
        load_15 = float(parts[2])

        # Get number of CPUs for context
        cpu_count = await ssh.exec("nproc")
        cpus = int(cpu_count.strip())

        # Check threshold and log warning if exceeded
        if load_1 > self.threshold * cpus:
            context.log("warn", f"High load detected: {load_1:.2f}")

        return {
            "load_1": load_1,
            "load_5": load_5,
            "load_15": load_15,
            "cpus": cpus,
            "threshold": self.threshold,
            "sample_count": count,
            "is_high": load_1 > self.threshold * cpus,
        }

    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """
        Render the plugin UI.

        Args:
            data: The data returned by collect(), or None if not yet collected
            error: Error message if collection failed, or None

        Returns:
            A Textual Widget to display (typically Static with Rich markup)
        """
        # Handle error state
        if error:
            return Static(f"[red bold]Error:[/red bold] [red]{error}[/red]")

        # Handle loading state
        if data is None:
            return Static("[blue]Loading load average...[/blue]")

        # Build the display
        lines = []

        lines.append("[bold]System Load Average[/bold]")
        lines.append("")

        # Color based on load relative to CPU count
        cpus = data["cpus"]

        for period, key, label in [
            (1, "load_1", "1 min"),
            (5, "load_5", "5 min"),
            (15, "load_15", "15 min"),
        ]:
            load = data[key]
            ratio = load / cpus

            if ratio < 0.7:
                color = "green"
            elif ratio < 1.0:
                color = "yellow"
            else:
                color = "red"

            bar_width = min(20, int(ratio * 20))
            bar = "█" * bar_width + "░" * (20 - bar_width)

            lines.append(f"  {label:>6}: [{color}]{bar}[/{color}] {load:.2f}")

        lines.append("")
        lines.append(f"[dim]CPUs: {cpus} | Threshold: {data['threshold']:.1f} | Samples: {data['sample_count']}[/dim]")

        if data["is_high"]:
            lines.append("")
            lines.append("[yellow bold]⚠ Load is above threshold![/yellow bold]")

        return Static("\n".join(lines))


# Export the plugin instance
# The loader will look for:
# 1. 'plugin' attribute (preferred)
# 2. 'Plugin' class
# 3. 'default' attribute
# 4. Any Plugin subclass instance
plugin = ExamplePlugin()
