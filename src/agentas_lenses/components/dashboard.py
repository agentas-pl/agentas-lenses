"""Main dashboard layout component."""

from typing import Any

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.widgets import Footer, Header, Static, TabbedContent, TabPane

from ..plugins.registry import PluginRegistry
from ..plugins.types import PluginInstance
from .connection_status import ConnectionStatus


class PluginContent(Static):
    """Container for plugin-rendered content."""

    plugin_id = reactive("")
    data: dict[str, Any] | None = None
    error: str | None = None

    def __init__(self, instance: PluginInstance, **kwargs) -> None:
        super().__init__(**kwargs)
        self._instance = instance
        self.plugin_id = instance.plugin.id

    def on_mount(self) -> None:
        """Initial render."""
        self._render_plugin()

    def update_data(self, data: dict[str, Any] | None, error: str | None) -> None:
        """Update plugin data and re-render."""
        self.data = data
        self.error = error
        self._render_plugin()

    def _render_plugin(self) -> None:
        """Render the plugin content."""
        widget = self._instance.plugin.render(
            self.data or self._instance.data,
            self.error or self._instance.error,
        )
        # Extract the content from the widget
        if hasattr(widget, "renderable"):
            self.update(widget.renderable)
        elif hasattr(widget, "_content"):
            self.update(widget._content)
        else:
            # For Static widgets, get their update value
            self.update(str(widget.render()))


class Dashboard(Container):
    """Main dashboard layout with tabs for each plugin."""

    def __init__(
        self,
        registry: PluginRegistry,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._registry = registry
        self._plugin_contents: dict[str, PluginContent] = {}

    def compose(self) -> ComposeResult:
        """Compose the dashboard layout."""
        yield ConnectionStatus(id="connection-status")

        # Create tabs for plugins with tab configuration
        with TabbedContent():
            for instance in self._registry.plugins:
                plugin = instance.plugin
                if plugin.tab_label:
                    label = f"[{plugin.tab_shortcut}] {plugin.tab_label}" if plugin.tab_shortcut else plugin.tab_label
                    with TabPane(label, id=f"tab-{plugin.id}"):
                        content = PluginContent(instance, id=f"content-{plugin.id}")
                        self._plugin_contents[plugin.id] = content
                        with VerticalScroll():
                            yield content

    def on_mount(self) -> None:
        """Set up data update callback."""
        self._registry.on_data(self._on_plugin_data)

    def _on_plugin_data(
        self, plugin_id: str, data: dict[str, Any] | None, error: str | None
    ) -> None:
        """Handle plugin data updates."""
        content = self._plugin_contents.get(plugin_id)
        if content:
            content.update_data(data, error)

    def update_connection_status(
        self, status: str, host: str = "", error: str = ""
    ) -> None:
        """Update the connection status display."""
        connection_status = self.query_one("#connection-status", ConnectionStatus)
        connection_status.status = status
        connection_status.host = host
        connection_status.error_message = error
