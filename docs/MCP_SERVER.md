# MCP Server - Claude Integration

The MCP (Model Context Protocol) server allows Claude Desktop and Claude Code to interact with your inventory system.

## Overview

The MCP server is a **separate package** that connects to the Inventory System's Agent API. It runs as a stdio server that Claude launches automatically.

**Repository:** [inventory-mcp-server](https://github.com/yourusername/inventory-mcp-server) *(update with actual URL)*

## Quick Setup

### 1. Install the MCP Server

```bash
# Clone the MCP server repo
git clone https://github.com/yourusername/inventory-mcp-server.git
cd inventory-mcp-server

# Install with pip
pip install -e .
```

### 2. Configure Claude Desktop

Edit your Claude Desktop config:

**macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
**Linux:** `~/.config/claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "inventory": {
      "command": "python",
      "args": ["-m", "inventory_mcp_server"],
      "env": {
        "INVENTORY_API_URL": "http://localhost:8080",
        "INVENTORY_API_KEY": "sk_inv_standard"
      }
    }
  }
}
```

### 3. Start the Inventory System

```bash
# Using Docker (recommended)
docker compose up -d

# Or development mode
cd backend && uvicorn app.main:app --port 8081
```

## API Keys

The MCP server uses the Inventory System's 3-tier API key authentication:

| Key | Access Level | Use Case |
|-----|--------------|----------|
| `sk_inv_readonly` | Read-only | Search, view items, check stock |
| `sk_inv_standard` | Standard | + Stock operations, imports, project management |
| `sk_inv_admin` | Admin | + Create categories/locations, delete projects |

**Change these keys in production!** Set in `.env`:
```bash
AGENT_API_KEY_READONLY=your-secure-key-1
AGENT_API_KEY_STANDARD=your-secure-key-2
AGENT_API_KEY_ADMIN=your-secure-key-3
```

## Available Tools

### Search & Discovery
| Tool | Description |
|------|-------------|
| `search_items` | Search items by keyword with filters |
| `get_item` | Get item details by ID or SKU |
| `check_stock` | Check current stock levels |
| `list_inventories` | List all inventories |

### Project Management
| Tool | Description |
|------|-------------|
| `list_projects` | List all projects (optional status filter) |
| `create_project` | Create a new project |
| `get_project` | Get project details by ID |
| `update_project` | Update project properties |
| `delete_project` | Delete a project (admin only) |

### Bill of Materials
| Tool | Description |
|------|-------------|
| `add_bom_item` | Add inventory item to project BOM |
| `remove_bom_item` | Remove item from project BOM |
| `allocate_bom_stock` | Allocate stock to a BOM item |
| `use_bom_stock` | Mark allocated stock as used |

## Example Usage with Claude

Once configured, you can ask Claude:

**Search & Stock:**
- "Search my inventory for ESP32 modules"
- "How many 10K resistors do I have?"
- "Show me items in the Electronics category"

**Projects:**
- "Create a new project called 'Weather Station'"
- "List my active projects"
- "What's the status of my LED Clock project?"

**Bill of Materials:**
- "Add 5 ESP32 boards to the Weather Station BOM"
- "Allocate stock for the LED Clock project"
- "What parts do I need for project #3?"

## Troubleshooting

### "Connection refused"
- Ensure the Inventory System is running (Docker or dev mode)
- Check the `INVENTORY_API_URL` in your Claude config
- Default: `http://localhost:8080` (Docker) or `http://localhost:8081` (dev)

### "Unauthorized" errors
- Verify your `INVENTORY_API_KEY` is correct
- Check the key has sufficient permissions for the operation
- Ensure the key matches one defined in the backend's `.env`

### Tools not appearing in Claude
- Restart Claude Desktop after config changes
- Check Claude Desktop logs for MCP connection errors
- Verify the MCP server package is installed correctly

## Architecture

```
┌─────────────────┐     stdio      ┌─────────────────┐
│  Claude Desktop │ ◄────────────► │   MCP Server    │
│  / Claude Code  │                │ (inventory-mcp) │
└─────────────────┘                └────────┬────────┘
                                            │ HTTP
                                            ▼
                                   ┌─────────────────┐
                                   │ Inventory System│
                                   │  Agent API      │
                                   │ /api/agent/*    │
                                   └─────────────────┘
```

The MCP server translates Claude's tool calls into REST API requests to the Inventory System's Agent API.
