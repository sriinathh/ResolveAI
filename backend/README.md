# ResolveAI backend

FastAPI and SQLAlchemy API. For the complete project setup, environment reference, architecture, routes, Docker instructions, and known limits, see the repository [README](../README.md) and [project audit](../PROJECT_AUDIT.md).

## Local setup (PowerShell)

From the repository root:

```powershell
python -m venv backend\venv
backend\venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Set a private `JWT_SECRET_KEY`, `DATABASE_URL`, and (for live AI) `GROQ_API_KEY` in `backend/.env`. Start PostgreSQL separately or from `backend/` with `docker compose up -d postgres`, then run:

```powershell
alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The migration should be applied before starting an upgraded deployment. The app retains startup schema helpers for local compatibility; they are not a replacement for reviewed Alembic upgrades. Migration execution against PostgreSQL was not verified in the audited environment.

## Development accounts

Run `python backend/seed.py` from the repository root against the database configured in `backend/.env`. This creates sample accounts if they do not already exist; it does not reset an existing account password. These credentials are for a disposable local database only.

| Role | Email | Password |
|---|---|---|
| Admin | `admin@resolveai.com` | `ResolveAI-dev-Admin-2026!` |
| Agent | `maya@resolveai.com` | `ResolveAI-dev-Maya-2026!` |
| Agent | `leo@resolveai.com` | `ResolveAI-dev-Leo-2026!` |
| Customer | `olivia@example.com` | `ResolveAI-dev-Olivia-2026!` |
| Customer | `james@example.com` | `ResolveAI-dev-James-2026!` |
| Customer | `sofia@example.com` | `ResolveAI-dev-Sofia-2026!` |

If a seeded email already exists with a different password, reset it through the application’s admin workflow or use another email for registration; rerunning the seed does not overwrite passwords.

## API and tests

OpenAPI is available at `/docs`; health is `GET /api/health`. The main route groups cover auth, users/teams, tickets/messages, dashboard, notifications, customer chat, AI, knowledge base, and authenticated WebSockets. For a current route overview, see the root README.

From the repository root:

```powershell
python -m pytest backend/tests -q --basetemp=backend/.pytest-run
```

Tests use SQLite and mock external Groq calls. They do not prove PostgreSQL migration, live Groq, Docker, or browser end-to-end behavior.

## Knowledge base

PDF, DOCX, and TXT documents are extracted and chunked, embedded locally with `sentence-transformers/all-MiniLM-L6-v2`, and indexed in persistent ChromaDB. On a fresh machine, download/cache that model once while network access is available:

```powershell
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

Configure `KNOWLEDGE_STORAGE_DIR` or `CHROMA_PERSIST_DIR` for persistent storage. The model runs locally, while retrieved excerpts are sent with the user question to Groq for answer generation. Scanned PDFs require OCR, which is not included. Upload processing currently runs in FastAPI background tasks, so a durable queue is a production follow-up.
