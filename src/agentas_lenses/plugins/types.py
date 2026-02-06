"""Plugin type definitions."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

from textual.widget import Widget

if TYPE_CHECKING:
    from ..ssh.client import SSHClient
    from .events import EventBus


@dataclass
class LogEntry:
    """Log entry for the application log."""

    timestamp: datetime
    level: str  # "info", "warn", "error"
    message: str
    source: str = "app"


@dataclass
class PluginContext:
    """Context passed to plugins during execution."""

    config: dict[str, Any] = field(default_factory=dict)
    _state: dict[str, Any] = field(default_factory=dict)
    _log_callback: Any = None
    _event_bus: "EventBus | None" = None
    _get_logs: Callable[[], list["LogEntry"]] | None = None

    def log(self, level: str, message: str) -> None:
        """Log a message to the application log."""
        if self._log_callback:
            self._log_callback(level, message)

    def subscribe(self, event: str, callback: Callable[[Any], None]) -> Callable[[], None]:
        """Subscribe to an event.

        Args:
            event: Event name to subscribe to
            callback: Function to call when event is published

        Returns:
            Unsubscribe function
        """
        if self._event_bus:
            return self._event_bus.subscribe(event, callback)
        return lambda: None  # No-op if no event bus

    def publish(self, event: str, data: Any = None) -> None:
        """Publish an event for other plugins to receive."""
        if self._event_bus:
            self._event_bus.publish(event, data)

    def get_state(self) -> dict[str, Any]:
        """Get the plugin's persistent state."""
        return self._state.copy()

    def set_state(self, key: str, value: Any) -> None:
        """Set a value in the plugin's persistent state."""
        self._state[key] = value

    def get_logs(self) -> list["LogEntry"]:
        """Get application logs from the registry."""
        if self._get_logs:
            return self._get_logs()
        return []


class Plugin(ABC):
    """Base class for all plugins."""

    # Required attributes
    id: str
    name: str
    version: str

    # Optional attributes
    description: str = ""
    author: str = ""

    # Tab configuration (optional - plugins without tabs are headless)
    tab_label: str | None = None
    tab_shortcut: str | None = None
    tab_icon: str | None = None

    # Collection configuration
    interval: int = 5  # Collection interval in seconds

    # Plugin CSS (optional - for plugin-specific styling)
    css: str = ""

    async def on_init(self, context: PluginContext) -> None:
        """Called when plugin is initialized."""
        pass

    async def on_connect(self, ssh: "SSHClient", context: PluginContext) -> None:
        """Called when SSH connection is established."""
        pass

    async def on_disconnect(self, context: PluginContext) -> None:
        """Called when SSH connection is lost."""
        pass

    async def on_destroy(self, context: PluginContext) -> None:
        """Called when plugin is being destroyed."""
        pass

    async def collect(self, ssh: "SSHClient", context: PluginContext) -> dict[str, Any]:
        """Collect data from the remote host.

        Override this method to implement data collection.

        Args:
            ssh: SSH client for command execution
            context: Plugin context with config and utilities

        Returns:
            Collected data as a dictionary
        """
        return {}

    @abstractmethod
    def render(self, data: dict[str, Any] | None, error: str | None) -> Widget:
        """Render the plugin UI.

        Args:
            data: Collected data from collect() or None if not yet collected
            error: Error message if collection failed

        Returns:
            Textual Widget to display
        """
        ...


@dataclass
class PluginInstance:
    """Runtime instance of a loaded plugin."""

    plugin: Plugin
    context: PluginContext
    data: dict[str, Any] | None = None
    error: str | None = None
    last_collection: datetime | None = None
    enabled: bool = True
