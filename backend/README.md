# CallMate AI — Backend Service

Autonomous multilingual voice call assistant backend powered by FastAPI, SQLAlchemy, and SQLite/PostgreSQL.

---

## 📁 Directory Architecture

```
backend/
├── app/
│   ├── api/v1/             # REST endpoints (auth, contacts, calls, admin, dashboard, etc.)
│   ├── core/               # Configuration, security, database session management
│   ├── models/             # SQLAlchemy ORM database models
│   ├── schemas/            # Pydantic v2 validation and serialization schemas
│   ├── services/           # Business logic (AI message generation, RBAC, telephony)
│   ├── worker/             # Background scheduler and recurring call dispatcher
│   └── main.py             # FastAPI app initialization, middleware, routes
├── scripts/                # Utility scripts (bootstrap_admin.py, setup_superadmin.py)
├── tests/                  # 22 automated Pytest test suites (100% passing)
├── Dockerfile              # Self-contained backend Docker container image
├── pytest.ini              # Pytest configuration
├── requirements.txt        # Python dependency manifest
├── run.py                  # Backend dev entrypoint with hot-reload
├── run_backend.ps1         # 1-click independent backend launcher
├── run_tests.ps1           # 1-click independent test runner
└── .env.example            # Environment variables template
```

---

## 🚀 Running the Backend Independently

### 1. Using PowerShell Script (Recommended)
```powershell
# From the backend directory
.\run_backend.ps1
```

### 2. Manual Execution
```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Run server with hot-reload
python run.py
```

- **Backend API URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **OpenAPI JSON Spec:** [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

---

## 🧪 Running Automated Tests

```powershell
# From the backend directory
.\run_tests.ps1
```
Or directly via pytest:
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

---

## 🔑 Environment Configuration

Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Key settings:
- `DATABASE_URL`: `sqlite+aiosqlite:///./callmate.db` (or PostgreSQL in production)
- `SUPERADMIN_EMAIL`: Primary admin email
- `SUPERADMIN_PASSWORD`: Primary admin password
- `SECRET_KEY`: Minimum 32-character HMAC secret
