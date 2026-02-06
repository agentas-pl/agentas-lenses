"""Main Textual application for Agentas Lenses."""

import asyncio
from getpass import getpass

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header

from .components.dashboard import Dashboard
from .config import Config, get_available_ssh_keys
from .plugins import PluginRegistry, load_plugins
from .plugins.available.logs import plugin as logs_plugin
from .ssh.client import SSHClient


class AgentasLensesApp(App):
    """Agentas Lenses - SSH-based observability framework."""

    TITLE = "Agentas Lenses"
    SUB_TITLE = "SSH-based observability"

    CSS = """
    Screen {
        background: $surface;
    }

    #connection-status {
        dock: top;
        height: 1;
        padding: 0 1;
        background: $surface-darken-1;
    }

    Dashboard {
        height: 100%;
    }

    TabbedContent {
        height: 100%;
    }

    TabPane {
        padding: 1;
    }

    PluginContent {
        height: auto;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("1", "switch_tab(1)", "Tab 1", show=False),
        Binding("2", "switch_tab(2)", "Tab 2", show=False),
        Binding("3", "switch_tab(3)", "Tab 3", show=False),
        Binding("4", "switch_tab(4)", "Tab 4", show=False),
        Binding("5", "switch_tab(5)", "Tab 5", show=False),
        Binding("6", "switch_tab(6)", "Tab 6", show=False),
        Binding("7", "switch_tab(7)", "Tab 7", show=False),
        Binding("8", "switch_tab(8)", "Tab 8", show=False),
        Binding("9", "switch_tab(9)", "Tab 9", show=False),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self, config: Config, use_password: bool = False) -> None:
        super().__init__()
        self.config = config
        self.use_password = use_password
        self._registry = PluginRegistry()
        self._ssh: SSHClient | None = None
        self._dashboard: Dashboard | None = None
        self._password: str | None = None

    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        yield Header()
        yield Dashboard(self._registry, id="dashboard")
        yield Footer()

    async def on_mount(self) -> None:
        """Initialize the application after mounting."""
        self._dashboard = self.query_one("#dashboard", Dashboard)

        # Load plugins
        await self._load_plugins()

        # Get password if needed (before entering Textual event loop)
        if self.use_password and not self.config.default_key:
            # Note: This will block - for a real app you'd want an input dialog
            self._password = getpass(f"Password for {self.config.default_user}@{self.config.default_host}: ")

        # Connect to SSH
        self._connect_ssh()

    async def _load_plugins(self) -> None:
        """Load and register plugins."""
        plugins = load_plugins(self.config.plugins)

        for plugin in plugins:
            # Special handling for logs plugin - give it registry access
            if plugin.id == "logs":
                plugin._registry = self._registry

            await self._registry.register(plugin)

        self._registry.log("info", f"Loaded {len(plugins)} plugins")

    @work(exclusive=True)
    async def _connect_ssh(self) -> None:
        """Connect to the SSH server."""
        host = self.config.default_host
        if not host:
            return

        if self._dashboard:
            self._dashboard.update_connection_status("connecting", host)

        self._ssh = SSHClient(
            host=host,
            username=self.config.default_user or "root",
            port=self.config.default_port,
            key_path=self.config.default_key,
            password=self._password,
        )

        try:
            await self._ssh.connect()
            self._registry.log("info", f"Connected to {host}")

            if self._dashboard:
                self._dashboard.update_connection_status("connected", host)

            # Notify plugins
            await self._registry.connect(self._ssh)

            # Add host to recent hosts
            self.config.add_recent_host(host)
            self.config.save()

        except Exception as e:
            error_msg = str(e)
            self._registry.log("error", f"Connection failed: {error_msg}")

            if self._dashboard:
                self._dashboard.update_connection_status("error", host, error_msg)

    def action_switch_tab(self, tab_number: int) -> None:
        """Switch to a specific tab."""
        tabbed = self.query_one("TabbedContent")
        tabs = list(tabbed.query("TabPane"))
        if 0 < tab_number <= len(tabs):
            tabbed.active = tabs[tab_number - 1].id

    @work(exclusive=True)
    async def action_refresh(self) -> None:
        """Manually refresh all plugins."""
        if not self._ssh or not self._ssh.connected:
            return

        for instance in self._registry.plugins:
            await self._registry.collect_once(instance.plugin.id)

        self._registry.log("info", "Manual refresh completed")

    async def on_unmount(self) -> None:
        """Clean up on application exit."""
        await self._registry.destroy()
        if self._ssh:
            await self._ssh.disconnect()
