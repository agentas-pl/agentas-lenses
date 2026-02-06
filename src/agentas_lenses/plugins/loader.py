"""Plugin discovery and loading."""

import importlib
import importlib.util
import sys
from pathlib import Path
from typing import Any

from ..config import PluginConfig, get_config_dir
from .types import Plugin


def load_builtin_plugin(name: str) -> Plugin | None:
    """Load a built-in plugin by name."""
    try:
        module = importlib.import_module(f"agentas_lenses.plugins.available.{name}")
        return _extract_plugin(module)
    except ImportError:
        return None


def load_package_plugin(name: str) -> Plugin | None:
    """Load a plugin from an installed package."""
    # Try agentas-lenses-plugin-{name} format
    package_name = f"agentas_lenses_plugin_{name.replace('-', '_')}"
    try:
        module = importlib.import_module(package_name)
        return _extract_plugin(module)
    except ImportError:
        pass

    # Try agentas_lenses_plugin_{name} format (underscore)
    try:
        module = importlib.import_module(package_name.replace("-", "_"))
        return _extract_plugin(module)
    except ImportError:
        return None


def load_file_plugin(path: str | Path) -> Plugin | None:
    """Load a plugin from a file path."""
    path = Path(path).expanduser().resolve()

    if not path.exists():
        return None

    # Generate a unique module name
    module_name = f"agentas_lenses_external_{path.stem}"

    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        return None

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module

    try:
        spec.loader.exec_module(module)
        return _extract_plugin(module)
    except Exception:
        del sys.modules[module_name]
        return None


def load_local_plugin(name: str) -> Plugin | None:
    """Load a plugin from the local plugins directory."""
    plugins_dir = get_config_dir() / "plugins"

    # Try as a directory with __init__.py
    plugin_dir = plugins_dir / name
    if plugin_dir.is_dir():
        init_file = plugin_dir / "__init__.py"
        if init_file.exists():
            return load_file_plugin(init_file)

    # Try as a single file
    plugin_file = plugins_dir / f"{name}.py"
    if plugin_file.exists():
        return load_file_plugin(plugin_file)

    return None


def load_plugin(plugin_spec: str | PluginConfig) -> Plugin | None:
    """Load a plugin from various sources.

    Discovery order:
    1. Built-in plugins
    2. Explicit path (if provided)
    3. NPM-style packages (agentas-lenses-plugin-{name})
    4. Local plugins (~/.config/agentas-lenses/plugins/)
    """
    if isinstance(plugin_spec, PluginConfig):
        name = plugin_spec.name
        path = plugin_spec.path
        if not plugin_spec.enabled:
            return None
    else:
        name = plugin_spec
        path = None

    # If path is explicitly provided, use it
    if path:
        return load_file_plugin(path)

    # Check if it looks like a file path
    if "/" in name or name.endswith(".py"):
        return load_file_plugin(name)

    # Try built-in plugins first
    plugin = load_builtin_plugin(name)
    if plugin:
        return plugin

    # Try installed packages
    plugin = load_package_plugin(name)
    if plugin:
        return plugin

    # Try local plugins
    plugin = load_local_plugin(name)
    if plugin:
        return plugin

    return None


def load_plugins(plugin_specs: list[str | PluginConfig]) -> list[Plugin]:
    """Load multiple plugins from specifications."""
    plugins = []

    for spec in plugin_specs:
        plugin = load_plugin(spec)
        if plugin:
            plugins.append(plugin)

    return plugins


def _extract_plugin(module: Any) -> Plugin | None:
    """Extract a Plugin instance from a module."""
    # Try 'plugin' attribute (preferred)
    if hasattr(module, "plugin"):
        plugin = module.plugin
        if isinstance(plugin, Plugin):
            return plugin

    # Try 'Plugin' class
    if hasattr(module, "Plugin"):
        cls = module.Plugin
        if isinstance(cls, type) and issubclass(cls, Plugin):
            return cls()

    # Try default export pattern
    if hasattr(module, "default"):
        default = module.default
        if isinstance(default, Plugin):
            return default

    # Look for any Plugin subclass
    for name in dir(module):
        if name.startswith("_"):
            continue
        obj = getattr(module, name)
        if isinstance(obj, Plugin):
            return obj
        if isinstance(obj, type) and issubclass(obj, Plugin) and obj is not Plugin:
            return obj()

    return None
