"""
Pytest configuration and fixtures for backend tests
Isolated test environment with in-memory SQLite database
"""
import pytest
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app


# Test database fixture (in-memory SQLite)
@pytest.fixture(scope="function")
def test_db():
    """Create a fresh in-memory database for each test"""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


# FastAPI test client fixture
@pytest.fixture(scope="function")
def client(test_db):
    """FastAPI test client with test database"""
    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# API key fixtures for auth testing
@pytest.fixture
def readonly_headers():
    """Headers with read-only API key"""
    return {"X-API-Key": "sk_inv_readonly"}


@pytest.fixture
def standard_headers():
    """Headers with standard API key"""
    return {"X-API-Key": "sk_inv_standard"}


@pytest.fixture
def admin_headers():
    """Headers with admin API key"""
    return {"X-API-Key": "sk_inv_admin"}
