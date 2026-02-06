"""Plugin system for Agentas Lenses."""

from .loader import load_plugin, load_plugins
from .registry import PluginRegistry
from .types import Plugin, PluginContext

__all__ = ["Plugin", "PluginContext", "PluginRegistry", "load_plugin", "load_plugins"]
