# ResolveAI project audit

Audit updated: 2026-12-08. Status means code plus relevant available verification; a feature is not marked production-verified merely because a route exists. See the evidence and environment limits below.

## Status summary

| Area | Status | Evidence / remaining gap |
|---|---|---|
| Screenshot-inspired dark inbox | Partial | Existing multicolumn UI and latest Vite build work. The reference image was not in this workspace, so pixel comparison and responsive browser checks were unavailable. |
| Authentication | Working with limits | Customer registration, login, JWT expiry, hashed passwords, profile routes, admin-controlled agent creation/activation, and role checks exist. Logout is client-side token removal; browser flows were not run. |
| Ticket/message APIs | Partial | CRUD, messages, search, pagination, status/priority/agent/team filters, assignment, internal notes, and customer ownership are implemented. Attachments and a durable ticket event-history API are missing; delete semantics and all role combinations need more coverage. |
| Organization isolation | Partial | Ticket/team/user/customer/document/dashboard queries and assignment validation are organization-scoped. No broad multi-tenant PostgreSQL integration test has been run. |
| Inbox interaction | Partial | Filters, sorting, search, team queues, selection, composer, notes, assignment and status controls are connected. Unread counters and full browser workflow coverage remain absent. |
| Groq AI | Partial | Provider service, structured outputs, timeout/error handling, support responses, classification, summaries, suggestions, and escalation exist. Tests mock Groq; live credentials and supported model behavior were not verified. |
| RAG / knowledge base | Partial | PDF/DOCX/TXT extraction, local MiniLM embeddings, persistent Chroma, ready-document filtering, organization filtering, source excerpts, reprocess/delete APIs exist. Admin upload/list UI and backend tests exist; OCR and duplicate/reprocess failure recovery require further validation. |
| Human handoff | Partial | Escalation state, persisted notifications, human takeover behavior and realtime event hooks exist. Agent availability and comprehensive repeated-failure behavior remain limited. |
| WebSockets | Partial | Authenticated ticket and notification sockets, typing, reconnecting client, origin checks and permission rechecks exist. Current managers are process-local; no Redis pub/sub or multi-worker test. |
| Notifications | Partial | Persistent list/read/read-all and realtime delivery paths are implemented. Verify every business event and unseen-count UX with integrated browser testing. |
| Dashboards / analytics | Partial | Role-sensitive workspace summaries use database API responses. Advanced charts, historical trends, date filters, category/sentiment analytics are missing. |
| Migrations / PostgreSQL | Partial, unverified | Alembic config and a non-dropping schema migration are present. Alembic was unavailable in the local environment and Docker Engine/PostgreSQL service was unavailable, so migration and PostgreSQL behavior are unverified. Startup compatibility schema helpers remain. |
| Docker deployment | Partial, unverified | Backend/frontend images, Nginx, PostgreSQL, model-cache step, persistent volumes, health checks and migration command are configured. Compose could not be run without Docker Engine. Redis is not part of the stack. |
| Frontend tests | Missing | No Vitest or React Testing Library dependencies/script. Production Vite build passes; build does not validate interaction behavior. |
| Backend tests | Partial | SQLite/TestClient suite covers auth, permissions, tickets, AI/RAG, notifications and WebSockets. No live Groq, PostgreSQL migration, browser, or full end-to-end system test. |
| GitHub readiness | Partial | README, audit, `.gitignore`, and env examples exist. Root workspace has no `.git`, so history, remote, and publishing were not checked. |

## Prioritized remaining work

### Critical before production use

- Run Alembic migration on a disposable PostgreSQL database, inspect resulting schema and preserve/upgrade a copy of representative existing data.
- Exercise all role/organization combinations against PostgreSQL and verify there are no tenant leaks in endpoints or WebSocket notifications.
- Run authenticated customer-to-agent flows in a browser with real PostgreSQL, Groq credentials, persistent Chroma, and WebSockets.
- Configure shared realtime/pub-sub and shared rate limiting before running multiple API workers.

### Important product gaps

- Ticket attachment upload/storage and ticket audit/history endpoints.
- Full admin analytics (date filters, daily volume, resolution trends, category and sentiment breakdowns).
- Customer-facing full ticket history/dashboard and richer profile/settings pages.
- Agent online/availability state and unread message counters.
- Frontend component/integration tests and responsive browser checks.
- Durable document-processing queue and OCR if scanned PDFs must be supported.

## Completed engineering updates

- Organization IDs and query boundaries for tickets, teams, users and dashboard data; validate ticket assignees, teams and selected customers within the caller's organization.
- Added admin user/agent and team management routes/UI; ticket filtering includes unassigned and created-by-me.
- Added authenticated ticket and per-user notification WebSockets with authorization checks at connection and broadcast time.
- Added persistent mark-all-read, new-ticket notification flows, and websocket notifications.
- Ticket plus initial message creation and notifications now share a transaction; message event publication follows commit.
- RAG only retrieves documents whose PostgreSQL processing status is ready.
- Added Alembic configuration/migration and a Compose stack with app services and persistent storage.
- Replaced visible inert inbox controls with working filters/actions or removed unsupported controls; added workspace views and customer-chat history restoration.
- Added this README and refreshed backend setup documentation.

## Verification evidence

- `python -m pytest backend/tests -q --basetemp=backend/.master-final-test`: 34 passed, 1 upstream OpenTelemetry deprecation warning.
- `npm.cmd run build`: passed after the latest UI edits.
- `python -m compileall -q backend/app backend/migrations`: passed.
- Offline MiniLM smoke check: cached `all-MiniLM-L6-v2` generated a 384-dimensional vector.
- Isolated runtime smoke check: FastAPI started on a temporary SQLite database and `/api/health` returned HTTP 200. Startup using the configured PostgreSQL URL did not bind because PostgreSQL is unavailable.
- Docker Engine was unavailable; localhost PostgreSQL was unavailable. Migration and Compose were not executed.
- Live Groq calls and browser/end-to-end workflows were not performed.

## Release checklist

- [x] Preserve the inbox layout and remove/develop dead visible controls.
- [x] Implement tenant scoping and validate related record ownership in the backend.
- [x] Add realtime endpoints and persisted notifications.
- [x] Add Alembic and Docker configuration.
- [x] Document commands, architecture, configuration, and limitations.
- [ ] Verify Alembic against PostgreSQL and existing data.
- [ ] Verify Docker Compose on a machine with Docker Engine.
- [ ] Run live Groq and complete browser workflows.
- [ ] Add frontend tests and remaining analytics/attachment/history features.
