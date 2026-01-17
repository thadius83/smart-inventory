"""
FastAPI main application
"""
import os
import uuid
import traceback
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, Depends
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from .database import engine, Base, DATA_DIR, get_db
from .middleware import WriteLockMiddleware, FrontendAuthMiddleware
from .routers import items, categories, import_router, locations, storage, stock, inventories, orders, agent_router, reports, admin, aliexpress_router, amazon_router, images, bulk_operations, settings, projects

load_dotenv()

# Create database tables
Base.metadata.create_all(bind=engine)

# Auto-seed AI settings on first run
from .database import SessionLocal
from .models.system_setting import SystemSetting
from .services.settings_service import SettingsService

def auto_seed_settings():
    """Auto-seed missing AI settings (first-time setup or after database restore)"""
    db = SessionLocal()
    try:
        settings_service = SettingsService(db)

        # Get existing AI settings
        existing_keys = {s.key for s in db.query(SystemSetting).filter(SystemSetting.category == 'ai').all()}

        # Define all AI settings with defaults
        ai_settings = [
            ('OPENAI_PROVIDER', 'ai', 'AI provider (azure, openai, ollama)', False, 'string', 'azure'),
            ('AZURE_OPENAI_ENDPOINT', 'ai', 'Azure OpenAI endpoint URL', False, 'string', ''),
            ('AZURE_OPENAI_API_KEY', 'ai', 'Azure OpenAI API key', True, 'string', ''),
            ('AZURE_OPENAI_DEPLOYMENT', 'ai', 'Azure OpenAI deployment name', False, 'string', ''),
            ('AZURE_OPENAI_API_VERSION', 'ai', 'Azure OpenAI API version', False, 'string', '2024-12-01-preview'),
            ('OPENAI_API_KEY', 'ai', 'OpenAI API key', True, 'string', ''),
            ('OPENAI_MODEL', 'ai', 'OpenAI model name', False, 'string', 'gpt-5.2'),
            ('OLLAMA_BASE_URL', 'ai', 'Ollama base URL', False, 'string', 'http://localhost:11434/v1'),
            ('OLLAMA_MODEL', 'ai', 'Ollama model name', False, 'string', 'llama3:8b'),
            ('AI_MAX_RETRIES', 'ai', 'Max AI request retries', False, 'integer', '3'),
            ('AI_RETRY_DELAY', 'ai', 'Delay between retries (seconds)', False, 'integer', '2'),
            ('AI_BATCH_SIZE', 'ai', 'Batch size for AI requests', False, 'integer', '10'),
            ('AI_REQUEST_TIMEOUT', 'ai', 'AI request timeout (seconds)', False, 'integer', '30'),
            ('AI_MAX_TOKENS_CATEGORIZATION', 'ai', 'Max tokens for categorization', False, 'integer', '500'),
            ('AI_MAX_TOKENS_ORDER_PARSING', 'ai', 'Max tokens for order parsing', False, 'integer', '16000'),
            ('AI_MAX_TOKENS_ITEM_PARSING', 'ai', 'Max tokens for item parsing', False, 'integer', '500'),
            ('AI_TEMPERATURE', 'ai', 'AI temperature (0.0-2.0)', False, 'float', '0.0'),
        ]

        created_count = 0
        for env_key, category, description, is_sensitive, value_type, default_value in ai_settings:
            # Skip if already exists
            if env_key in existing_keys:
                continue

            # Use .env value if available, otherwise use default
            final_value = os.getenv(env_key, default_value)

            # Create setting (even if empty - users can fill in via UI)
            settings_service.set(
                key=env_key,
                value=final_value,
                value_type=value_type,
                category=category,
                description=description,
                is_sensitive=is_sensitive
            )
            created_count += 1

        if created_count > 0:
            db.commit()
            print(f"✓ Auto-seeded {created_count} missing AI settings")
        else:
            print("✓ All AI settings present")

    except Exception as e:
        print(f"⚠ Auto-seed failed: {e}")
        db.rollback()
    finally:
        db.close()

auto_seed_settings()


def auto_seed_defaults():
    """Auto-seed default inventory and categories on first run only"""
    db = SessionLocal()
    try:
        from .models.inventory import Inventory
        from .models.category import Category

        # Check if setup has been completed before
        setup_flag = db.query(SystemSetting).filter(
            SystemSetting.key == "SETUP_COMPLETED"
        ).first()

        if setup_flag:
            return  # Not first run, skip

        print("First run detected - setting up defaults...")

        # Create default inventory if none exists
        inventory_count = db.query(Inventory).count()
        if inventory_count == 0:
            db.add(Inventory(
                name="Main Inventory",
                is_default=True,
                description="Default inventory"
            ))
            print("  ✓ Created default inventory")

        # Create default categories if none exist
        category_count = db.query(Category).count()
        if category_count == 0:
            default_categories = [
                ("Electronics", "Electronic components and devices"),
                ("Tools", "Hand tools and power tools"),
                ("Hardware", "Nuts, bolts, fasteners"),
                ("Cables & Connectors", "Wires and connectors"),
                ("Storage", "Storage and organizers"),
            ]
            for name, desc in default_categories:
                db.add(Category(name=name, description=desc, icon="📦"))
            print(f"  ✓ Created {len(default_categories)} default categories")

        # Mark setup as completed
        from datetime import datetime
        db.add(SystemSetting(
            key="SETUP_COMPLETED",
            value=datetime.now().isoformat(),
            value_type="string",
            category="system",
            description="Timestamp of initial setup"
        ))

        db.commit()
        print("✓ First run setup completed")

    except Exception as e:
        print(f"⚠ Auto-seed defaults failed: {e}")
        db.rollback()
    finally:
        db.close()

auto_seed_defaults()

# Port configuration (default 8081 for dev, 8080 for Docker)
PORT = int(os.getenv("PORT", "8081"))

# Initialize FastAPI app
app = FastAPI(
    title="Inventory Management API",
    version="1.0.0",
    description="AI-powered inventory management system with universal input",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Global exception handlers for production reliability
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with consistent JSON response"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Catch all unhandled exceptions and log them"""
    error_id = str(uuid.uuid4())[:8]

    # Log full stack trace
    print(f"[ERROR {error_id}] Unhandled exception: {str(exc)}")
    traceback.print_exc()

    # Return user-friendly error
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "An unexpected error occurred",
            "error_id": error_id,
            "technical_details": str(exc) if os.getenv("DEBUG") else None
        }
    )

# CORS middleware for frontend
cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://localhost:5173,http://localhost:8000,http://localhost:8081,http://localhost:8080"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in cors_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Frontend authentication middleware - validates X-Frontend-Key header
app.add_middleware(FrontendAuthMiddleware)

# Write lock middleware - blocks writes during bulk imports
app.add_middleware(WriteLockMiddleware)

# Include routers
app.include_router(bulk_operations.router)  # Bulk operations (must be before items.router)
app.include_router(items.router)
app.include_router(categories.router)
app.include_router(import_router.router)
app.include_router(locations.router)
app.include_router(storage.router)
app.include_router(stock.router)
app.include_router(inventories.router)
app.include_router(orders.router)
app.include_router(agent_router.router)  # Agent/MCP API
app.include_router(reports.router)  # Reports
app.include_router(admin.router)  # Admin operations
app.include_router(aliexpress_router.router)  # AliExpress bulk import
app.include_router(amazon_router.router)  # Amazon order history import
app.include_router(images.router)  # Image management
app.include_router(settings.router)  # System settings
app.include_router(projects.router)  # Projects & BOM

# Mount static files for uploaded images
UPLOADS_DIR = DATA_DIR.parent / "backend" / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")


@app.get("/")
def root():
    """API root endpoint"""
    return {
        "message": "Inventory Management API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.get("/api/first-run")
def check_first_run(db: Session = Depends(get_db)):
    """Check if welcome message should be shown (first run only)"""
    # Check if welcome has already been shown
    welcome_shown = db.query(SystemSetting).filter(
        SystemSetting.key == "WELCOME_SHOWN"
    ).first()

    if welcome_shown:
        return {"first_run": False}

    # Check if this was a fresh setup
    setup_flag = db.query(SystemSetting).filter(
        SystemSetting.key == "SETUP_COMPLETED"
    ).first()

    if setup_flag:
        # Mark welcome as shown so it only appears once
        from datetime import datetime
        db.add(SystemSetting(
            key="WELCOME_SHOWN",
            value=datetime.now().isoformat(),
            value_type="string",
            category="system",
            description="Welcome message has been displayed"
        ))
        db.commit()
        return {"first_run": True}

    return {"first_run": False}
