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

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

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

## Launchers (Sway / Wayland)

### .desktop file (rofi / wofi / app launchers)

Place in `~/.local/share/applications/agentas-lenses.desktop`:

```ini
[Desktop Entry]
Name=Agentas Lenses
Exec=foot --app-id agentas-lenses /path/to/.venv/bin/agentas-lenses
Type=Application
Terminal=false
Categories=System;Monitor;
Comment=SSH-based observability framework
```

### Sway floating window rule

Add to your sway config (`~/.config/sway/config`) to open the app as a floating window in the top-right corner:

```
for_window [app_id="agentas-lenses"] floating enable, resize set 900 600, move position 1010 10
```

### Waybar custom module

Add `"custom/agentas-lenses"` to your `modules-right` and define the module.

The `exec` should point to a script file (waybar doesn't support inline commands well). Create `~/.config/waybar/scripts/agentas-lenses.sh`:

```bash
#!/bin/bash
if ping -c1 -W2 YOUR_HOST >/dev/null 2>&1; then
    echo '{"text": "lenses", "alt": "up", "tooltip": "YOUR_HOST - online"}'
else
    echo '{"text": "lenses", "alt": "down", "tooltip": "YOUR_HOST - offline"}'
fi
```

Create a toggle script at `~/.config/waybar/scripts/agentas-lenses-toggle.sh` to show/hide via scratchpad:

```bash
#!/bin/bash
if swaymsg '[app_id=agentas-lenses] scratchpad show' 2>/dev/null | grep -q '"success": true'; then
    exit 0
fi
if swaymsg '[app_id=agentas-lenses] move scratchpad' 2>/dev/null | grep -q '"success": true'; then
    exit 0
fi
foot --app-id agentas-lenses /path/to/.venv/bin/agentas-lenses &
```

Make both scripts executable (`chmod +x`), then add the module:

```jsonc
"custom/agentas-lenses": {
    "format": "{icon} {text}",
    "return-type": "json",
    "interval": 30,
    "exec": "~/.config/waybar/scripts/agentas-lenses.sh",
    "format-icons": {
        "up": "󰒋",
        "down": "󰒎"
    },
    "on-click": "~/.config/waybar/scripts/agentas-lenses-toggle.sh"
}
```

## Plugin Development

See [PLUGIN_DEVELOPMENT.md](PLUGIN_DEVELOPMENT.md) for details on creating custom plugins.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed architecture documentation.

## License

MIT
