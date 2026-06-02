# DataBridge

## Project Overview
DataBridge is a full-stack data connectivity and transfer platform built with FastAPI (backend) and React + Vite (frontend). It allows authenticated users to register data source connections, discover database objects, launch transfer jobs, and monitor operational status.

## Features
- JWT-based authentication with access and refresh tokens.
- Connection management for PostgreSQL, MySQL, SQLite, and MSSQL metadata support.
- Data discovery APIs: schemas, tables, columns, and row previews.
- Transfer job lifecycle: create, run in background, list, inspect logs, cancel.
- Monitoring APIs for connection health and transfer statistics.
- Security controls: CORS allowlist, trusted hosts, security headers, rate limiting.

## Architecture Overview
- Backend: FastAPI app with route modules under app/api/routes, SQLAlchemy async ORM, and service layer for connection/transfer execution.
- Frontend: React SPA using Axios and React Router, served separately via Vite.
- Internal state DB: SQLAlchemy-backed app database defined by DATABASE_URL.
- External database engines: Dynamically created in app/services/connection_manager.py based on stored connection metadata.

## Technology Stack
- Python 3.12
- FastAPI, Starlette, SlowAPI
- SQLAlchemy 2 async
- Pydantic v2 + pydantic-settings
- Python-JOSE (JWT), bcrypt, cryptography
- React 18, Vite 5, Axios
- PostgreSQL (Dockerized local deployment)
- Pytest for backend tests

## Folder Structure
```text
databridge_final/
  backend/
    app/
      api/routes/           # FastAPI route modules
      core/                 # Settings, database, dependencies, security
      models/               # SQLAlchemy ORM models
      schemas/              # Pydantic request/response schemas
      services/             # Connection and transfer business logic
      main.py               # FastAPI app setup and middleware
    tests/                  # Pytest suite
    requirements.txt
    .env.example
  frontend/
    src/
      pages/                # Route pages
      components/           # Shared UI components
      api.js                # Axios client
  Dockerfile
  docker-compose.yml
  README.md
```

## Installation Guide
1. Clone the repository.
2. Open project root at databridge_final.
3. Create backend environment file:
   - Copy backend/.env.example to backend/.env.
4. Create a Python virtual environment and install dependencies:
   - Windows PowerShell:
     - `cd backend`
     - `python -m venv .venv`
     - `.venv\\Scripts\\Activate.ps1`
     - `pip install -r requirements.txt`
5. Install frontend dependencies:
   - `cd ../frontend`
   - `npm install`

## Environment Variables
Primary backend variables are read from backend/.env.

Required security values:
- SECRET_KEY: JWT signing key.
- ENCRYPTION_KEY: Fernet key for stored DB credentials.

Core app values:
- APP_NAME
- DEBUG
- DATABASE_URL
- ACCESS_TOKEN_EXPIRE_MINUTES
- REFRESH_TOKEN_EXPIRE_DAYS
- ALLOWED_ORIGINS
- MAX_PREVIEW_ROWS
- MAX_TRANSFER_BATCH_SIZE
- TRANSFER_TIMEOUT_SECONDS
- RATE_LIMIT_PER_MINUTE
- AUTH_RATE_LIMIT_PER_MINUTE

Use backend/.env.example as the canonical template.

## Database Configuration
DataBridge stores users, connections, and transfer jobs in DATABASE_URL.

Supported local configurations:
- SQLite (default in template):
  - `DATABASE_URL=sqlite+aiosqlite:///./databridge.db`
- PostgreSQL:
  - `DATABASE_URL=postgresql+asyncpg://<user>:<password>@<host>:5432/<database>`

On startup, backend initializes ORM tables via app/core/database.py:init_db().

## Running Locally
### Backend
1. `cd backend`
2. Activate virtual environment.
3. `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`

### Frontend
1. In another terminal: `cd frontend`
2. `npm run dev`

Default local URLs:
- Backend API: http://localhost:8000
- Frontend: http://localhost:5173

## Running with Docker
At project root (databridge_final):
1. Ensure backend/.env contains valid SECRET_KEY and ENCRYPTION_KEY.
2. Run:
   - `docker-compose up --build`

Services:
- backend: FastAPI at http://localhost:8000
- db: PostgreSQL at localhost:5432 with persistent volume db_data

Notes:
- backend service overrides DATABASE_URL to point at the Compose PostgreSQL container.
- Existing backend/.env values are still loaded for other settings (JWT, encryption, CORS, etc.).

## Running Tests
From backend directory:
1. `pytest -q`

Current suite includes:
- tests/test_health.py
- tests/test_database.py
- tests/test_connections.py
- tests/test_transfer.py

The suite uses:
- FastAPI TestClient
- Dependency overrides for get_db and get_current_user
- Isolated SQLite test database lifecycle managed in tests/conftest.py

## API Documentation (Swagger/ReDoc)
When backend is running:
- Swagger UI: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc
- OpenAPI JSON: http://localhost:8000/api/openapi.json

## Assumptions and Limitations
- Transfer execution runs in FastAPI background tasks; no external task queue is configured.
- The current transfer engine assumes compatible source/destination schema semantics for selected columns.
- Transfer filtering is allowlist-validated but still string-based SQL, so strict operational governance is recommended.
- Docker Compose file provisions backend + PostgreSQL only; frontend remains a separate local dev process unless extended.
- Built-in table initialization is simple metadata create_all and does not include migration tooling.
