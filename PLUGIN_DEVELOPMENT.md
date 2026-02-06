# Plugin Development Guide

## Overview

Agentas Lenses uses a plugin architecture that allows you to extend the monitoring capabilities without modifying the core application.

## Plugin Structure

A plugin is a Python module that exports a `Plugin` class or instance:

```python
from agentas_lenses.plugins.types import Plugin, PluginContext
from agentas_lenses.ssh.client import SSHClient
from textual.widgets import Static

class MyMonitorPlugin(Plugin):
    """Custom monitoring plugin."""

    id = "my-monitor"
    name = "My Monitor"
    version = "1.0.0"
    description = "Monitors custom metrics"
    author = "Your Name"

    # Tab configuration
    tab_label = "Monitor"
    tab_shortcut = "m"

    # Collection interval in seconds
    interval = 5

    async def on_init(self, context: PluginContext) -> None:
        """Called when plugin is initialized."""
        context.log("info", "Plugin initialized")

    async def on_connect(self, ssh: SSHClient, context: PluginContext) -> None:
        """Called when SSH connection is established."""
        pass

    async def on_disconnect(self, context: PluginContext) -> None:
        """Called when SSH connection is lost."""
        pass

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict:
        """Collect data from the remote host."""
        result = await ssh.exec("uptime")
        return {"uptime": result.strip()}

    def render(self, data: dict | None, error: str | None) -> "Widget":
        """Render the plugin UI."""
        if error:
            return Static(f"[red]Error: {error}[/red]")
        if data is None:
            return Static("[blue]Loading...[/blue]")
        return Static(f"Uptime: {data['uptime']}")

# Export the plugin
plugin = MyMonitorPlugin()
```

## Plugin Discovery

Plugins are discovered in the following order:

1. **Built-in plugins**: `agentas_lenses.plugins.available.*`
2. **Installed packages**: `agentas_lenses_plugin_*`
3. **Local plugins**: `~/.config/agentas-lenses/plugins/`
4. **Explicit paths**: Full path to plugin file in config

## Configuration

Plugins can be configured in `~/.config/agentas-lenses/config.json`:

```json
{
  "plugins": [
    "system",
    "docker",
    "logs",
    "agentas-lenses-plugin-kubernetes",
    "~/.config/agentas-lenses/plugins/my-plugin.py",
    {
      "name": "my-monitor",
      "path": "/path/to/plugin.py",
      "enabled": true,
      "config": {
        "interval": 10,
        "custom_option": "value"
      }
    }
  ]
}
```

## Plugin Context

The `PluginContext` provides utilities for plugins:

```python
class PluginContext:
    config: dict          # Plugin-specific configuration

    def log(self, level: str, message: str) -> None:
        """Log a message to the application log."""

    def emit(self, event: str, data: Any) -> None:
        """Emit an event for other plugins to listen to."""

    def get_state(self) -> dict:
        """Get the plugin's persistent state."""

    def set_state(self, key: str, value: Any) -> None:
        """Set a value in the plugin's persistent state."""
```

## SSH Client

The `SSHClient` provides async command execution:

```python
class SSHClient:
    async def exec(self, command: str, timeout: float = 30.0) -> str:
        """Execute a command and return stdout."""

    async def exec_stream(self, command: str) -> AsyncIterator[str]:
        """Stream command output line by line."""

    @property
    def connected(self) -> bool:
        """Check if connected."""
```

## Best Practices

1. **Handle errors gracefully**: Always catch exceptions in `collect()`
2. **Use appropriate intervals**: Don't poll too frequently
3. **Keep UI simple**: Terminal space is limited
4. **Document your plugin**: Include a README and examples
5. **Test thoroughly**: Test with different server configurations

## Example: File Monitor Plugin

```python
from agentas_lenses.plugins.types import Plugin, PluginContext
from agentas_lenses.ssh.client import SSHClient
from textual.widgets import Static
from textual.containers import Vertical

class FileMonitorPlugin(Plugin):
    id = "file-monitor"
    name = "File Monitor"
    version = "1.0.0"

    tab_label = "Files"
    tab_shortcut = "f"
    interval = 10

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict:
        path = context.config.get("path", "/var/log")
        result = await ssh.exec(f"ls -lah {path} | head -20")
        return {"files": result}

    def render(self, data: dict | None, error: str | None) -> "Widget":
        if error:
            return Static(f"[red]Error: {error}[/red]")
        if data is None:
            return Static("[blue]Loading...[/blue]")
        return Static(data["files"])

plugin = FileMonitorPlugin()
```
