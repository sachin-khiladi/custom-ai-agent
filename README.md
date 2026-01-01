# Weather MCP Server

A basic Model Context Protocol (MCP) server that provides weather information using the National Weather Service API.

## Features

This server implements two tools:

1. **get_alerts** - Get active weather alerts for a US state
   - Input: Two-letter state code (e.g., CA, NY)
   - Returns: Formatted list of active weather alerts

2. **get_forecast** - Get weather forecast for a location
   - Input: Latitude and longitude coordinates
   - Returns: 5-day weather forecast with temperature and details

## Requirements

- Python 3.10 or higher
- uv (Python package manager)

## Installation

1. Install dependencies:
```bash
uv sync
```

## Testing

### Run the MCP Inspector

The MCP Inspector provides a web-based interface to test your server:

```bash
uv run mcp dev weather.py
```

This will:
- Start the server
- Launch a web interface (typically at http://localhost:6274)
- Allow you to test tools interactively

### Run the API test

Test the NWS API connectivity:

```bash
uv run python test_weather.py
```

### Run the server directly

```bash
uv run weather.py
```

The server communicates via STDIO using the JSON-RPC protocol.

## Usage with Claude Desktop

To use this server with Claude Desktop, add it to your configuration file:

**macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "weather": {
      "command": "uv",
      "args": [
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-servers",
        "run",
        "weather.py"
      ]
    }
  }
}
```

Replace `/ABSOLUTE/PATH/TO/mcp-servers` with the actual path to this directory.

After updating the config, restart Claude Desktop completely.

## Example Queries

Once connected to Claude Desktop, you can ask:

- "What are the active weather alerts in Texas?"
- "What's the weather forecast for San Francisco?"
- "Get me weather alerts for California"
- "What's the forecast for coordinates 37.7749, -122.4194?"

## Project Structure

- `weather.py` - Main MCP server implementation
- `test_weather.py` - API connectivity test script
- `pyproject.toml` - Project dependencies and configuration
- `README.md` - This file

## API Details

This server uses the National Weather Service API:
- Base URL: https://api.weather.gov
- No API key required
- Only works for US locations

## Troubleshooting

Check Claude Desktop logs:
```bash
tail -n 20 -f ~/Library/Logs/Claude/mcp*.log
```

Common issues:
- Server not showing: Check JSON syntax in config, verify absolute paths
- Tool calls failing: Check logs, ensure server runs without errors
- Grid point errors: NWS API only works for US coordinates
