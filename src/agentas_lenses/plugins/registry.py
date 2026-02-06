"""Plugin lifecycle and data collection management."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Any

from ..ssh.client import SSHClient
from .events import EventBus
from .types import LogEntry, Plugin, PluginContext, PluginInstance


class PluginRegistry:
    """Manages plugin lifecycle and data collection."""

    def __init__(self) -> None:
        """Initialize the registry."""
        self._instances: dict[str, PluginInstance] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._ssh: SSHClient | None = None
        self._logs: list[LogEntry] = []
        self._log_callbacks: list[Callable[[LogEntry], None]] = []
        self._data_callbacks: list[Callable[[str, dict[str, Any] | None, str | None], None]] = []
        self._event_bus = EventBus()

    @property
    def plugins(self) -> list[PluginInstance]:
        """Get all registered plugin instances."""
        return list(self._instances.values())

    @property
    def logs(self) -> list[LogEntry]:
        """Get application logs."""
        return self._logs.copy()

    def on_log(self, callback: Callable[[LogEntry], None]) -> None:
        """Register a callback for log events."""
        self._log_callbacks.append(callback)

    def on_data(
        self, callback: Callable[[str, dict[str, Any] | None, str | None], None]
    ) -> None:
        """Register a callback for data updates."""
        self._data_callbacks.append(callback)

    def _emit_log(self, entry: LogEntry) -> None:
        """Emit a log entry to all callbacks."""
        self._logs.append(entry)
        # Keep only last 100 logs
        if len(self._logs) > 100:
            self._logs = self._logs[-100:]
        for callback in self._log_callbacks:
            callback(entry)
        # Publish to event bus for plugins
        self._event_bus.publish("log", entry)

    def _emit_data(
        self, plugin_id: str, data: dict[str, Any] | None, error: str | None
    ) -> None:
        """Emit a data update to all callbacks."""
        for callback in self._data_callbacks:
            callback(plugin_id, data, error)

    def log(self, level: str, message: str, source: str = "app") -> None:
        """Add a log entry."""
        entry = LogEntry(
            timestamp=datetime.now(),
            level=level,
            message=message,
            source=source,
        )
        self._emit_log(entry)

    def add(self, plugin: Plugin, config: dict[str, Any] | None = None) -> None:
        """Add a plugin to the registry (synchronous, no init)."""
        context = PluginContext(
            config=config or {},
            _log_callback=lambda level, msg: self.log(level, msg, plugin.id),
            _event_bus=self._event_bus,
            _get_logs=lambda: self._logs.copy(),
        )

        instance = PluginInstance(plugin=plugin, context=context)
        self._instances[plugin.id] = instance

    async def register(self, plugin: Plugin, config: dict[str, Any] | None = None) -> None:
        """Register and initialize a plugin."""
        context = PluginContext(
            config=config or {},
            _log_callback=lambda level, msg: self.log(level, msg, plugin.id),
            _event_bus=self._event_bus,
            _get_logs=lambda: self._logs.copy(),
        )

        instance = PluginInstance(plugin=plugin, context=context)
        self._instances[plugin.id] = instance

        try:
            await plugin.on_init(context)
            self.log("info", f"Plugin '{plugin.name}' initialized", plugin.id)
        except Exception as e:
            self.log("error", f"Failed to initialize plugin '{plugin.name}': {e}", plugin.id)
            instance.error = str(e)

    async def initialize_all(self) -> None:
        """Initialize all registered plugins (call on_init)."""
        for instance in self._instances.values():
            try:
                await instance.plugin.on_init(instance.context)
                self.log("info", f"Plugin '{instance.plugin.name}' initialized", instance.plugin.id)
            except Exception as e:
                pid = instance.plugin.id
                self.log("error", f"Failed to initialize plugin: {e}", pid)
                instance.error = str(e)

    async def unregister(self, plugin_id: str) -> None:
        """Unregister and destroy a plugin."""
        instance = self._instances.get(plugin_id)
        if not instance:
            return

        # Stop collection task
        await self._stop_collection(plugin_id)

        # Call destroy hook
        try:
            await instance.plugin.on_destroy(instance.context)
        except Exception as e:
            self.log("error", f"Error destroying plugin '{plugin_id}': {e}", plugin_id)

        del self._instances[plugin_id]

    async def connect(self, ssh: SSHClient) -> None:
        """Called when SSH connection is established."""
        self._ssh = ssh

        for instance in self._instances.values():
            try:
                await instance.plugin.on_connect(ssh, instance.context)
                self.log("info", f"Plugin '{instance.plugin.name}' connected", instance.plugin.id)
            except Exception as e:
                self.log(
                    "error",
                    f"Plugin '{instance.plugin.name}' on_connect failed: {e}",
                    instance.plugin.id,
                )

        # Start collection tasks
        for plugin_id in self._instances:
            await self._start_collection(plugin_id)

    async def disconnect(self) -> None:
        """Called when SSH connection is lost."""
        # Stop all collection tasks
        for plugin_id in list(self._tasks.keys()):
            await self._stop_collection(plugin_id)

        # Call disconnect hooks
        for instance in self._instances.values():
            try:
                await instance.plugin.on_disconnect(instance.context)
            except Exception as e:
                self.log(
                    "error",
                    f"Plugin '{instance.plugin.name}' on_disconnect failed: {e}",
                    instance.plugin.id,
                )

        self._ssh = None

    async def _start_collection(self, plugin_id: str) -> None:
        """Start data collection for a plugin."""
        instance = self._instances.get(plugin_id)
        if not instance or not instance.enabled:
            return

        if plugin_id in self._tasks:
            return  # Already running

        task = asyncio.create_task(self._collection_loop(plugin_id))
        self._tasks[plugin_id] = task

    async def _stop_collection(self, plugin_id: str) -> None:
        """Stop data collection for a plugin."""
        task = self._tasks.pop(plugin_id, None)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def _collection_loop(self, plugin_id: str) -> None:
        """Collection loop for a single plugin."""
        instance = self._instances.get(plugin_id)
        if not instance or not self._ssh:
            return

        interval = instance.plugin.interval

        while True:
            try:
                data = await instance.plugin.collect(self._ssh, instance.context)
                instance.data = data
                instance.error = None
                instance.last_collection = datetime.now()
                self._emit_data(plugin_id, data, None)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                error_msg = str(e)
                instance.error = error_msg
                self.log("error", f"Collection failed: {error_msg}", plugin_id)
                self._emit_data(plugin_id, None, error_msg)

            await asyncio.sleep(interval)

    async def collect_once(self, plugin_id: str) -> dict[str, Any] | None:
        """Perform a single collection for a plugin."""
        instance = self._instances.get(plugin_id)
        if not instance or not self._ssh:
            return None

        try:
            data = await instance.plugin.collect(self._ssh, instance.context)
            instance.data = data
            instance.error = None
            instance.last_collection = datetime.now()
            self._emit_data(plugin_id, data, None)
            return data
        except Exception as e:
            instance.error = str(e)
            self._emit_data(plugin_id, None, str(e))
            return None

    def get_instance(self, plugin_id: str) -> PluginInstance | None:
        """Get a plugin instance by ID."""
        return self._instances.get(plugin_id)

    async def destroy(self) -> None:
        """Destroy all plugins and clean up."""
        await self.disconnect()
        for plugin_id in list(self._instances.keys()):
            await self.unregister(plugin_id)
