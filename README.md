# ResolveAI
<p align="center">
  <img src="https://res.cloudinary.com/dfeyi8eom/image/upload/Screenshot_2026-12-08_154507_dl1eyk.png" alt="ResolveAI Screenshot" width="1000">
</p>
ResolveAI is an AI-assisted customer support inbox built around a FastAPI API, a React/Vite client, PostgreSQL persistence, and a local ChromaDB knowledge index. It preserves the existing dark, multi-column inbox as the primary workspace. The app is intended as a demonstrable development project; read the verification and limitations sections before treating it as production-ready.

## Features

- Customer registration and JWT login, hashed passwords, role checks, and account activation controls.
- Ticket and message APIs with customer ownership, agent/team visibility, organization scoping, assignments, statuses, priorities, internal notes, search, and filters.
- Customer website chat and a staff inbox with live ticket and notification WebSocket events.
- Groq-powered customer support, ticket classification, summaries, suggested replies, and human escalation. Provider calls are server-side and tests mock them.
- Admin PDF, DOCX, and TXT knowledge uploads; text extraction; local MiniLM embeddings; persistent ChromaDB vectors; organization-scoped retrieval and source excerpts.
- Persistent notifications, role-sensitive workspace summaries, agent/team management, and Docker Compose deployment configuration.

## Architecture

```mermaid
flowchart LR
  Browser[React + Vite inbox] -->|HTTP / WebSocket| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Files[Persistent uploaded files]
  API --> Embed[Local Sentence Transformers]
  Embed --> Chroma[(Persistent ChromaDB)]
  API -->|grounded context / support prompts| Groq[Groq API]
  API -->|ticket and notification events| Browser
```

### RAG workflow

```mermaid
flowchart LR
  Upload[Admin uploads PDF / DOCX / TXT] --> Extract[Extract and chunk text]
  Extract --> Metadata[(PostgreSQL document status)]
  Extract --> Embed[Local MiniLM embeddings]
  Embed --> Vectors[(ChromaDB with org/document metadata)]
  Question[Customer question] --> Query[Embed and retrieve ready documents]
  Vectors --> Query
  Query -->|relevant excerpts and sources| LLM[Groq]
  LLM --> Answer[Grounded response or human handoff]
```

The backend checks document organization and ready status when retrieving. If no relevant material is found, the RAG route uses its unsupported-answer/handoff behavior rather than treating an invented policy as a source. Uploaded files are untrusted input. Embedding runs locally; answer generation sends the question and retrieved context to Groq.

## Project layout

```text
ResolveAI/
├── src/                         # React inbox and workspace UI
├── public/                      # Static assets
├── backend/
│   ├── app/api/                 # FastAPI routes, including WebSockets
│   ├── app/models/              # SQLAlchemy entities
│   ├── app/services/            # AI, RAG, tickets, notifications, realtime
│   ├── migrations/              # Alembic environment and migration
│   ├── tests/                   # pytest API and service tests
│   ├── seed.py                  # Development-only sample data
│   └── docker-compose.yml       # PostgreSQL and application services
├── Dockerfile.frontend
├── nginx.conf
├── .env.example
└── PROJECT_AUDIT.md
```

## Requirements and environment

For local development use Python 3.11+, Node.js/npm, and PostgreSQL. A valid Groq API key is needed for live AI responses. Docker Compose can provision PostgreSQL and run the app stack, but Docker Engine availability and the compose workflow have not been verified in this environment.

Copy `.env.example` to `.env` and set at least a strong `POSTGRES_PASSWORD`. Copy `backend/.env.example` to `backend/.env`, set a unique `JWT_SECRET_KEY`, and configure:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy PostgreSQL URL; local default uses port 5434 in the provided compose file. |
| `JWT_SECRET_KEY` | Private signing secret; never commit it. |
| `GROQ_API_KEY` | Server-side Groq credential; do not prefix with `VITE_`. |
| `GROQ_MODEL` | Groq model identifier, configurable without code changes. |
| `GROQ_TIMEOUT_SECONDS` | Provider timeout. |
| `KNOWLEDGE_STORAGE_DIR` | Persistent root for uploads and ChromaDB data. |
| `CHROMA_PERSIST_DIR` | Optional direct ChromaDB path override. |
| `FRONTEND_URL` | Allowed client origin for CORS/WebSocket origin checks. |
| `VITE_API_BASE_URL` | Optional API base URL; leave blank when using the Vite/Nginx proxy. |

See `backend/.env.example` for the complete backend configuration. Keep `.env` files, credentials, and persistent customer data out of source control.

## Local setup

From the repository root in PowerShell:

```powershell
python -m venv backend\venv
backend\venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

Install frontend dependencies:

```powershell
npm install
```

Start PostgreSQL separately or use the compose PostgreSQL service. Set `DATABASE_URL` to match the running instance. On a fresh machine, download the embedding model once while network access is available:

```powershell
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

Apply migrations and start backend (from repository root):

```powershell
alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
npm run dev
```

The Vite development proxy forwards `/api` and WebSocket traffic to `127.0.0.1:8000`. The API health endpoint is `GET /api/health`; interactive API documentation is at `/docs` while the backend is running.

For development-only sample records, run `python backend/seed.py` after the database schema is ready. Seed credentials are printed/documented in `backend/README.md`; never reuse them outside a disposable development database.

## API overview

All protected HTTP endpoints use `Authorization: Bearer <access_token>`.

| Area | Routes |
|---|---|
| Authentication | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Users and teams | `/api/users`, `/api/users/agents`, `/api/users/customers`, `/api/teams` |
| Tickets and messages | `GET/POST /api/tickets`, `GET/PATCH/DELETE /api/tickets/{id}`, `GET/POST /api/tickets/{id}/messages` |
| Customer chat and AI | `POST /api/chat`, `POST /api/ai/chat`, `/api/ai/rag-chat`, AI ticket classify/suggest/summarize/escalate routes |
| Knowledge base | `/api/knowledge-base/upload`, `/api/knowledge-base/documents`, document details/delete/reprocess, `/api/knowledge-base/stats` |
| Dashboards | `/api/dashboard/stats`, `/api/dashboard/recent-tickets`, `/api/dashboard/agent-performance` |
| Notifications | `/api/notifications`, `PATCH /api/notifications/{id}/read`, `PATCH /api/notifications/read-all` |
| Realtime | `/api/ws/tickets/{ticket_id}`, `/api/ws/notifications` |
| Health | `GET /api/health` |

See OpenAPI at `/docs` for request and response schemas. Ticket WebSocket clients authenticate with a JWT message after connecting; server-side permissions are checked before joining and again when events are broadcast.

## Database and migrations

SQLAlchemy models cover users, organizations, teams, tickets, messages, notifications, and knowledge documents. Ticket and team organization identifiers enforce tenant scoping in the service/API queries. The Alembic migration is designed to add missing tenant and AI fields without dropping existing rows. The app also retains startup schema helpers for local compatibility; production upgrades should run Alembic explicitly before starting app workers. The migration has not been executed against PostgreSQL in this environment, so verify it against a backup/staging database before upgrading a deployment.

## Tests and build

```powershell
python -m pytest backend/tests -q --basetemp=backend/.pytest-run
npm run build
```

Current backend tests use SQLite and mock external Groq calls. The frontend has a production build check but no Vitest/React Testing Library suite is configured. PostgreSQL migrations, browser workflows, live Groq calls, and Docker Compose are not verified here; see [PROJECT_AUDIT.md](PROJECT_AUDIT.md) for the evidence and prioritized remaining work.

## Docker

After configuring the root `.env` and `backend/.env`, from `backend/`:

```powershell
docker compose up --build
```

Compose defines PostgreSQL, an embedding-model cache step, the FastAPI service, and an Nginx frontend. Persistent database and knowledge storage volumes are configured. The compose stack automatically invokes Alembic before Uvicorn. This setup could not be run because Docker Engine was unavailable when audited. Review `backend/docker-compose.yml`, `.env.example`, and `nginx.conf`; use a managed secret store and persistent volumes in deployment. Back up PostgreSQL and Chroma/upload storage together. Configure TLS at the ingress and restrict CORS to trusted origins.

## Security and known limits

- Groq keys and JWT secrets belong only in backend environment configuration.
- API role and tenant checks protect ticket, team, user, and document access; continue reviewing every new endpoint for equivalent checks.
- In-memory rate limiting and WebSocket connection managers are single-process. Multi-worker deployments need shared rate limiting/pub-sub, such as Redis.
- Document extraction does not include OCR. Background processing is in-process, so durable worker queues are a production follow-up.
- Ticket attachments, comprehensive ticket event history, agent presence, detailed trend/category/sentiment analytics, and full frontend workflow tests remain incomplete.
- No PostgreSQL service, live Groq key, or Docker daemon was available for end-to-end verification.

## App preview

![ResolveAI customer support inbox showing the conversation list, chat workspace, customer details, and support chat widget](docs/images/resolveai-inbox.png)

*ResolveAI inbox preview. The screenshot asset belongs at `docs/images/resolveai-inbox.png` so GitHub can render it directly from the repository.*

Additional screenshots of the knowledge base and role-based workspace can be added in the same `docs/images/` folder.

## GitHub publishing

This workspace did not contain a `.git` directory during audit. After reviewing `.gitignore` and removing any local customer data, initialize a repository, inspect `git status`, commit the source and documentation, create an empty GitHub repository, then add its remote and push the chosen branch. Do not add `.env`, uploaded documents, model caches, Chroma data, database volumes, or seed credentials intended for real environments.

## Resume description

**ResolveAI — AI-powered customer support platform:** Built a role-based support inbox with FastAPI, React, PostgreSQL, authenticated WebSockets, and a Groq-backed assistant. Implemented document-grounded support using local Sentence Transformers embeddings and persistent ChromaDB retrieval, with organization-scoped sources, notifications, and human escalation.

## Interview walkthrough

Explain the request path from React through the authenticated FastAPI route to SQLAlchemy; how role and organization filters constrain ticket access; how documents move from extraction through local embedding and Chroma retrieval before grounded context reaches Groq; and how persisted messages/notifications produce WebSocket events. Be explicit that PostgreSQL migration execution, live provider behavior, Docker, and browser workflows still require environment-backed validation.
