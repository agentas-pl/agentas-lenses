"""SSH client for remote command execution."""

import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import asyncssh


class SSHClient:
    """Async SSH client for remote command execution."""

    def __init__(
        self,
        host: str,
        username: str,
        port: int = 22,
        key_path: Path | None = None,
        password: str | None = None,
    ) -> None:
        """Initialize SSH client.

        Args:
            host: Remote host to connect to
            username: SSH username
            port: SSH port
            key_path: Path to SSH private key
            password: SSH password (if not using key)
        """
        self.host = host
        self.username = username
        self.port = port
        self.key_path = key_path
        self.password = password
        self._connection: asyncssh.SSHClientConnection | None = None
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        """Check if connected to remote host."""
        return self._connection is not None

    async def connect(self) -> None:
        """Establish SSH connection."""
        async with self._lock:
            if self._connection is not None:
                return

            # Read ~/.ssh/config for IdentityFile, Port, User, etc.
            ssh_config = Path.home() / ".ssh" / "config"
            config_paths = [str(ssh_config)] if ssh_config.exists() else []

            options: dict[str, Any] = {
                "host": self.host,
                "username": self.username,
                "port": self.port,
                "known_hosts": None,  # Disable host key checking for simplicity
                "config": config_paths,
            }

            # Use SSH agent if available
            agent_sock = os.environ.get("SSH_AUTH_SOCK")
            if agent_sock:
                options["agent_path"] = agent_sock

            if self.key_path:
                options["client_keys"] = [str(self.key_path)]
            if self.password:
                options["password"] = self.password

            self._connection = await asyncssh.connect(**options)

    async def disconnect(self) -> None:
        """Close SSH connection."""
        async with self._lock:
            if self._connection:
                self._connection.close()
                await self._connection.wait_closed()
                self._connection = None

    async def exec(self, command: str, timeout: float = 30.0) -> str:
        """Execute a command on the remote host.

        Args:
            command: Command to execute
            timeout: Command timeout in seconds

        Returns:
            Command stdout output

        Raises:
            ConnectionError: If not connected
            asyncio.TimeoutError: If command times out
        """
        if not self._connection:
            raise ConnectionError("Not connected to remote host")

        result = await asyncio.wait_for(
            self._connection.run(command, check=False),
            timeout=timeout,
        )
        return result.stdout or ""

    async def exec_stream(self, command: str) -> AsyncIterator[str]:
        """Execute a command and stream output line by line.

        Args:
            command: Command to execute

        Yields:
            Lines of output

        Raises:
            ConnectionError: If not connected
        """
        if not self._connection:
            raise ConnectionError("Not connected to remote host")

        async with self._connection.create_process(command) as process:
            if process.stdout:
                async for line in process.stdout:
                    yield line.rstrip("\n")

    async def __aenter__(self) -> "SSHClient":
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self.disconnect()
