"""Agentas Lenses - SSH-based observability framework with terminal UI."""

__version__ = "0.1.0"

from .app import AgentasLensesApp
from .config import Config, load_config
from .ssh.client import SSHClient

__all__ = ["AgentasLensesApp", "Config", "load_config", "SSHClient"]
