# Inventory Management System

AI-powered inventory management with multi-source import, project tracking, and Claude integration.

## Features

### Import & Cataloging
- **AI-Powered Import** - Paste order emails, upload PDFs, or import CSV files - AI automatically extracts items, prices, and categorizes
- **Multi-Source Support** - Amazon orders, AliExpress bulk exports, Mouser/DigiKey invoices, manual entry
- **Smart Categorization** - 60+ hierarchical categories with AI suggestions
- **Duplicate Detection** - Identifies existing items and offers merge options
- **Bulk Import** - Process 100s of items with background jobs and progress tracking

### Inventory Management
- **Multi-Inventory** - Separate inventories for Electronics, Tools, Kitchen, Workshop, etc.
- **Stock Operations** - Add, remove, adjust, reserve, release, transfer with full audit trail
- **Bulk Operations** - Move, tag, categorize, or delete 100s of items at once with undo
- **Location Tracking** - Hierarchical locations with storage container labels
- **Image Management** - Multiple images per item with auto-generated thumbnails

### Projects & BOM
- **Project Tracking** - Create projects and track parts used
- **Bill of Materials** - Generate BOMs from inventory
- **Cost Tracking** - Automatic project cost calculation
- **Usage History** - Track which items were used in which projects

### Search & Reporting
- **Advanced Search** - Filter by inventory, category, location, tags, supplier
- **Global Search Bar** - Keyboard shortcut (Cmd/Ctrl+K) with instant suggestions
- **10 Built-in Reports** - Inventory value, low stock, recent additions, supplier analysis, and more
- **CSV Export** - Export any report to CSV

### Integrations
- **MCP Server** - Claude Desktop/Code integration for natural language inventory management
- **REST API** - Full REST API with OpenAPI/Swagger documentation
- **3-Tier Authentication** - Read-only, standard, and admin API access levels

### Developer Experience
- **Local AI Option** - Use Ollama for free, private AI processing (no API costs)
- **Transaction-First** - Complete audit trail for all stock changes
- **Soft Delete** - Restore deleted items with full history
- **Dark Mode** - Full dark mode support throughout

## Quick Start

### With Docker (Recommended)

```bash
# Clone repository
git clone https://github.com/thadius83/smart-inventory.git
cd smart-inventory

# Configure environment
cp .env.example .env
# Edit .env with your AI provider settings

# Start services
docker compose up -d

# Access application
open http://localhost:8080
```

### Local Development

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8081

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

**Access:**
- Docker: http://localhost:8080
- Development: http://localhost:5173 (frontend) + http://localhost:8081 (API)

## AI Configuration

The system supports three AI providers:

### Azure OpenAI (Cloud)
- Fast processing (~22s for 17 items)
- High accuracy
- Requires API key

### OpenAI (Cloud)
- Standard OpenAI API
- Requires API key

### Ollama (Local)
- Free and private
- Works offline
- High accuracy with `qwen2.5-coder:7b`
- Slower (~113s for 17 items)
- Requires local GPU (7GB VRAM recommended)

**Recommended:** Ollama with `qwen2.5-coder:7b` for best balance of cost and privacy.

Configure in `.env`:
```bash
# Azure
OPENAI_PROVIDER=azure
AZURE_OPENAI_API_KEY=your-key
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/

# OR OpenAI
OPENAI_PROVIDER=openai
OPENAI_API_KEY=your-key

# OR Ollama
OPENAI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=qwen2.5-coder:7b
```

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy 2.0, SQLite
- **Frontend:** React 19, TypeScript, Tailwind CSS, Vite
- **AI:** Azure OpenAI, OpenAI, or Ollama (local)
- **Deployment:** Docker Compose

## Documentation

- [Quick Start Guide](QUICK_START.md) - Detailed setup and usage
- [MCP Server Integration](docs/MCP_SERVER.md) - Claude Desktop/Code integration
- [API Documentation](http://localhost:8081/docs) - Interactive API docs (when running)

## MCP Integration

Use with Claude Desktop or Claude Code for natural language inventory management. See [MCP Server Documentation](docs/MCP_SERVER.md) for setup instructions.

**Example queries:**
- "Search my inventory for ESP32 modules"
- "How many 10K resistors do I have?"
- "Create a new project called Weather Station"
- "Add 5 Arduino boards to the Weather Station BOM"

## Database

- **Storage:** Single SQLite file (`data/inventory.db`)
- **Backup:** Copy the database file before major operations
- **Performance:** Sub-second search on 10,000+ items

## Testing

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

## License

MIT License - see LICENSE file for details.

## Support

- **Issues:** GitHub Issues
- **API Docs:** http://localhost:8080/docs (when running with Docker)

## Acknowledgments

Built with:
- [FastAPI](https://fastapi.tiangolo.com/) - Backend framework
- [React](https://reactjs.org/) - Frontend library
- [Tailwind CSS](https://tailwindcss.com/) - Styling
- [SQLAlchemy](https://www.sqlalchemy.org/) - Database ORM
- [MCP Protocol](https://modelcontextprotocol.io/) - Claude integration
