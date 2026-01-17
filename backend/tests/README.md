# Backend Tests

Isolated test suite for critical paths (60-70% coverage target).

## Setup

```bash
cd backend/tests
pip install -r requirements.txt
```

## Running Tests

```bash
# From backend/ directory
pytest tests/

# With coverage
pytest tests/ --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/test_auth.py

# Verbose output
pytest tests/ -v

# Stop on first failure
pytest tests/ -x
```

## Test Structure

- `conftest.py` - Fixtures and test configuration
- `test_auth.py` - API key authentication (3 permission levels)
- `test_stock_ops.py` - Transaction-first architecture
- `test_import.py` - Duplicate detection
- `test_reports.py` - Report data accuracy

## Key Fixtures

- `test_db` - In-memory SQLite database (fresh for each test)
- `client` - FastAPI test client
- `readonly_headers` - Read-only API key headers
- `standard_headers` - Standard API key headers
- `admin_headers` - Admin API key headers

## Notes

- Tests use in-memory database (no impact on production data)
- Each test gets a fresh database
- Environment variables set in conftest.py
