# Agentas Lenses

A modular SSH-based observability framework with a terminal UI built with Python and Textual.

## Features

- **Agentless Monitoring**: Monitor remote Linux systems via SSH - no client agent installation required
- **Real-time Dashboard**: Live terminal UI with tab-based navigation
- **Plugin System**: Extensible architecture for custom monitoring plugins
- **Built-in Plugins**:
  - **System**: CPU, memory, disk, network, top processes
  - **Docker**: Container status, resource usage, logs
  - **Logs**: Application event log viewer

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/agentas-lenses.git
cd agentas-lenses

# Install with pip
pip install -e .

# Or with uv
uv pip install -e .
```

## Usage

```bash
# Connect to a remote host
agentas-lenses --host 192.168.1.100 --user ubuntu

# With custom SSH key
agentas-lenses --host 192.168.1.100 --user ubuntu --key ~/.ssh/id_rsa

# Custom port and interval
agentas-lenses --host 192.168.1.100 --user ubuntu --port 2222 --interval 5
```

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `1-9` | Switch to tab 1-9 |
| `Tab` | Next tab |
| `Shift+Tab` | Previous tab |
| `↑/↓` | Scroll content |
| `q` | Quit application |

## Configuration

Configuration is stored in `~/.config/agentas-lenses/config.json`:

```json
{
  "default_key": "~/.ssh/id_rsa",
  "default_user": "ubuntu",
  "default_host": "192.168.1.100",
  "interval": 2,
  "plugins": ["system", "docker", "logs"]
}
```

## Plugin Development

See [PLUGIN_DEVELOPMENT.md](PLUGIN_DEVELOPMENT.md) for details on creating custom plugins.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed architecture documentation.

## License

MIT
