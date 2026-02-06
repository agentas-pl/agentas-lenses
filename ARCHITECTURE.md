# Architecture

## Overview

Agentas Lenses is a modular SSH-based observability framework built with Python and Textual. It provides real-time monitoring of remote systems through a terminal UI.

## Technology Stack

- **Textual**: Terminal UI framework (React-like for terminals)
- **asyncssh**: Async SSH client library
- **Pydantic**: Data validation and settings management
- **Click**: CLI argument parsing
- **Rich**: Terminal formatting and styling

## Project Structure

```
src/agentas_lenses/
├── __init__.py              # Package exports
├── __main__.py              # CLI entry point
├── app.py                   # Main Textual application
├── config.py                # Configuration management
├── ssh/
│   ├── __init__.py
│   └── client.py            # SSH connection & command execution
├── plugins/
│   ├── __init__.py
│   ├── types.py             # Plugin interface definitions
│   ├── loader.py            # Plugin discovery & loading
│   ├── registry.py          # Plugin lifecycle management
│   └── available/           # Built-in plugins
│       ├── system/          # System metrics
│       ├── docker/          # Docker monitoring
│       └── logs/            # Event log display
└── components/
    ├── __init__.py
    ├── dashboard.py         # Main layout
    ├── connection_status.py # Connection indicator
    └── tabs.py              # Tab navigation
```

## Data Flow

```
1. CLI parses arguments (--host, --user, --key, --port, --interval)
2. Load config from ~/.config/agentas-lenses/config.json
3. Initialize Textual application
4. Load plugins from config
5. Create SSH connection
6. Start data collection workers (asyncio tasks)
7. Update reactive attributes on data arrival
8. Textual re-renders components automatically
```

## Plugin System

Plugins follow a standard interface:

```python
from agentas_lenses.plugins.types import Plugin, PluginContext

class MyPlugin(Plugin):
    id = "my-plugin"
    name = "My Plugin"
    version = "1.0.0"

    tab_label = "MyTab"
    tab_shortcut = "m"

    async def collect(self, ssh: SSHClient, context: PluginContext) -> dict:
        result = await ssh.exec("command")
        return {"data": result}

    def render(self, data: dict) -> Widget:
        return Static(f"Data: {data}")
```

## State Management

- **Reactive Attributes**: Textual's built-in reactivity system
- **Plugin State**: Each plugin maintains its own state
- **Global Store**: Shared state for logs and connection status

## Key Design Decisions

1. **Asyncio**: All I/O operations are async for better performance
2. **Plugin Isolation**: Each plugin has its own state and collection interval
3. **Graceful Degradation**: Plugin failures don't crash the application
4. **Hot Reload Ready**: Architecture supports future plugin hot-reloading
