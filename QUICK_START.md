# Quick Start Guide - Inventory System

## Overview

This guide covers setup and common operations for the Inventory Management System.

## Quick Access

When running with Docker:
- **Web UI**: http://localhost:8080
- **API Docs**: http://localhost:8080/docs (Swagger UI)

When running in development mode:
- **Frontend UI**: http://localhost:5173
- **Backend API**: http://localhost:8081
- **API Docs**: http://localhost:8081/docs

---

## Starting the System

### Docker (Recommended)

```bash
# Start
docker compose up -d

# View logs
docker compose logs -f

# Stop
docker compose down

# Rebuild after code changes
docker compose up -d --build
```

### Development Mode

**Backend (Port 8081)**
```bash
cd backend
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8081 --reload
```

**Frontend (Port 5173)**
```bash
cd frontend
npm install
npm run dev
```

---

## Core Features

### 1. Universal Import (Paste → Parse → Import)
- Paste order emails, invoices, or upload PDFs
- AI extracts items with high accuracy
- Automatic categorization and duplicate detection
- **Providers**: Azure OpenAI, OpenAI, or Ollama (local)

### 2. Stock Operations (2-3 clicks)
- Add/Remove stock with usage tracking
- Reserve/Release for projects
- Adjust quantities (corrections)
- Transfer between locations
- Complete transaction history

### 3. Multi-Inventory System
- Separate inventories (Electronics, Tools, etc.)
- AI detects correct inventory from items
- User override before parsing
- Inventory-specific categories

### 4. Search & Filter
- Full-text search (title, SKU, tags)
- Filter by inventory, category, location, container
- Hierarchical category browsing

---

## Common API Operations

### List Items
```bash
# All items
curl "http://localhost:8080/api/items?page=1&page_size=50"

# Filter by inventory
curl "http://localhost:8080/api/items?inventory_id=1"

# Search
curl "http://localhost:8080/api/items?search=ESP32"
```

### Stock Operations
```bash
# Add stock
curl -X POST "http://localhost:8080/api/stock/1/add" \
  -H "Content-Type: application/json" \
  -d '{"quantity": 10, "reason": "Restocking"}'

# Remove stock (usage)
curl -X POST "http://localhost:8080/api/stock/1/remove" \
  -H "Content-Type: application/json" \
  -d '{"quantity": 2, "reason": "Used in Project X"}'

# Transaction history
curl "http://localhost:8080/api/stock/1/history?limit=50"
```

### Inventories
```bash
# List all inventories with stats
curl "http://localhost:8080/api/inventories/stats"

# Create new inventory
curl -X POST "http://localhost:8080/api/inventories" \
  -H "Content-Type: application/json" \
  -d '{"name": "Tools", "icon": "🔧", "color": "#EF4444"}'
```

### Import Items
```bash
# Parse text
curl -X POST "http://localhost:8080/api/import/parse" \
  -H "Content-Type: application/json" \
  -d '{"text": "Order #123\nArduino Uno x5 @ $25.00", "source": "email"}'

# Upload PDF
curl -X POST "http://localhost:8080/api/import/parse-pdf" \
  -F "file=@order.pdf" \
  -F "source=digikey"
```

---

## Configuration

### Environment Variables (.env)

```bash
# AI Provider (azure | openai | ollama)
OPENAI_PROVIDER=azure

# Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_API_KEY=your-key
AZURE_OPENAI_DEPLOYMENT=gpt-4o

# OpenAI
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini

# Ollama (free, local)
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=qwen2.5-coder:7b

# Frontend Authentication
FRONTEND_API_KEY=your-secure-key

# Agent API Keys (for MCP integration)
AGENT_API_KEY_READONLY=your-readonly-key
AGENT_API_KEY_STANDARD=your-standard-key
AGENT_API_KEY_ADMIN=your-admin-key
```

### Frontend Environment (frontend/.env)
```bash
VITE_API_URL=http://localhost:8081
VITE_FRONTEND_API_KEY=your-secure-key
```

---

## Ollama Local AI Setup

For free, private AI processing:

1. **Install Ollama**: https://ollama.ai
2. **Pull a model**:
   ```bash
   ollama pull qwen2.5-coder:7b
   ```
3. **Start Ollama**:
   ```bash
   ollama serve
   ```
4. **Configure .env**:
   ```bash
   OPENAI_PROVIDER=ollama
   OLLAMA_BASE_URL=http://localhost:11434/v1
   OLLAMA_MODEL=qwen2.5-coder:7b
   ```

**Recommended Models:**
- `qwen2.5-coder:7b` - Best accuracy, ~113s per order
- `llama3:8b` - Good balance of speed and accuracy

---

## Troubleshooting

### Backend Not Starting
```bash
# Check if port is in use
lsof -ti:8081

# Kill and restart
lsof -ti:8081 | xargs kill -9
```

### Frontend Build Issues
```bash
cd frontend
rm -rf node_modules package-lock.json
npm install
npm run dev
```

### Docker Issues
```bash
# View logs
docker compose logs -f

# Rebuild from scratch
docker compose down
docker compose build --no-cache
docker compose up -d
```

### Database Locked
```bash
# Stop all instances
docker compose down

# Remove lock files (if using SQLite)
rm data/inventory.db-shm data/inventory.db-wal

# Restart
docker compose up -d
```

---

## System Architecture

```
┌──────────────────────┐      ┌──────────────────────┐
│   React Frontend     │◄─────┤   FastAPI Backend    │
│   (Vite + Tailwind)  │      │   (Python 3.10+)     │
├──────────────────────┤      ├──────────────────────┤
│ • Universal Input    │      │ • Items API          │
│ • Stock Operations   │      │ • Stock Service      │
│ • Category Admin     │      │ • Import Service     │
│ • Inventory Mgmt     │      │ • AI Service         │
└──────────────────────┘      └──────────┬───────────┘
                                         │
                              ┌──────────▼──────────┐
                              │   SQLite Database   │
                              │   (data/inventory.db)│
                              └──────────┬──────────┘
                                         │
                              ┌──────────▼──────────┐
                              │    AI Providers     │
                              ├─────────────────────┤
                              │ • Azure OpenAI      │
                              │ • OpenAI            │
                              │ • Ollama (local)    │
                              └─────────────────────┘
```

---

## Next Steps

1. **First Run**: Visit http://localhost:8080 and complete the setup wizard
2. **Import Items**: Use Universal Input to paste an order email or upload a PDF
3. **Organize**: Set up categories and locations for your items
4. **Projects**: Create projects and track parts usage with BOMs
5. **MCP Integration**: Set up Claude Desktop/Code integration for natural language queries

See [MCP Server Documentation](docs/MCP_SERVER.md) for AI assistant integration.
