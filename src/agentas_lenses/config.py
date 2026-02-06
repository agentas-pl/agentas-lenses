"""Configuration management for Agentas Lenses."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


def get_config_dir() -> Path:
    """Get the configuration directory."""
    config_dir = Path.home() / ".config" / "agentas-lenses"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_path() -> Path:
    """Get the configuration file path."""
    return get_config_dir() / "config.json"


class PluginConfig(BaseModel):
    """Configuration for a single plugin."""

    name: str
    path: str | None = None
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class Config(BaseModel):
    """Application configuration."""

    default_key: Path | None = None
    default_user: str | None = None
    default_host: str | None = None
    default_port: int = 22
    interval: int = 2
    recent_hosts: list[str] = Field(default_factory=list)
    plugins: list[str | PluginConfig] = Field(
        default_factory=lambda: ["system", "docker", "logs"]
    )

    def add_recent_host(self, host: str) -> None:
        """Add a host to the recent hosts list."""
        if host in self.recent_hosts:
            self.recent_hosts.remove(host)
        self.recent_hosts.insert(0, host)
        self.recent_hosts = self.recent_hosts[:10]  # Keep only last 10

    def save(self) -> None:
        """Save configuration to file."""
        config_path = get_config_path()
        data = self.model_dump(mode="json")
        # Convert Path objects to strings
        if data.get("default_key"):
            data["default_key"] = str(data["default_key"])
        config_path.write_text(json.dumps(data, indent=2))


def load_config() -> Config:
    """Load configuration from file or return defaults."""
    config_path = get_config_path()

    if config_path.exists():
        try:
            data = json.loads(config_path.read_text())
            # Convert string paths to Path objects
            if data.get("default_key"):
                data["default_key"] = Path(data["default_key"]).expanduser()
            return Config(**data)
        except (json.JSONDecodeError, ValueError):
            pass

    # Return default config
    config = Config()

    # Try to find a default SSH key
    ssh_dir = Path.home() / ".ssh"
    for key_name in ["id_ed25519", "id_rsa", "id_ecdsa"]:
        key_path = ssh_dir / key_name
        if key_path.exists():
            config.default_key = key_path
            break

    return config


def get_available_ssh_keys() -> list[Path]:
    """Get list of available SSH private keys."""
    ssh_dir = Path.home() / ".ssh"
    keys = []

    if ssh_dir.exists():
        for file in ssh_dir.iterdir():
            if file.is_file() and not file.suffix == ".pub":
                # Check if it looks like a private key
                try:
                    content = file.read_text()
                    if "PRIVATE KEY" in content:
                        keys.append(file)
                except (PermissionError, UnicodeDecodeError):
                    pass

    return sorted(keys)
