from contextlib import asynccontextmanager
import asyncio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from . import models  # register model tables before create_all
from .config import settings
from .database import Base, engine, upgrade_ai_ticket_columns, upgrade_organization_columns, upgrade_ticket_creator_column, upgrade_ticket_team_organization_columns, upgrade_message_sources
from .api import auth, users, teams, tickets, messages, notifications, dashboard, chat, ai, knowledge_base, document_upload, rag_chat, websocket
from .services.realtime_service import ticket_connections, user_notification_connections

@asynccontextmanager
async def lifespan(_app: FastAPI):
    ticket_connections.bind_loop(asyncio.get_running_loop())
    user_notification_connections.bind_loop(asyncio.get_running_loop())
    Base.metadata.create_all(bind=engine)
    upgrade_organization_columns()
    upgrade_ticket_team_organization_columns()
    upgrade_ticket_creator_column()
    upgrade_ai_ticket_columns()
    upgrade_message_sources()
    try:
        yield
    finally:
        await ticket_connections.close_all()
        await user_notification_connections.close_all()

app = FastAPI(title="ResolveAI API", version="2.0.0", debug=False, lifespan=lifespan)
allowed_origins=[settings.frontend_url]
if settings.environment != "production":
    allowed_origins.extend(["http://localhost:5173","http://127.0.0.1:5173"])
app.add_middleware(CORSMiddleware, allow_origins=list(dict.fromkeys(allowed_origins)), allow_credentials=True, allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"], allow_headers=["Authorization","Content-Type"])

@app.exception_handler(Exception)
async def safe_server_error(_request: Request, _exc: Exception):
    return JSONResponse(status_code=500, content={"detail":"An unexpected server error occurred"})

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(teams.router)
app.include_router(tickets.router)
app.include_router(messages.router)
app.include_router(notifications.router)
app.include_router(dashboard.router)
app.include_router(chat.router)
app.include_router(ai.router)
app.include_router(knowledge_base.router)
app.include_router(document_upload.router)
app.include_router(rag_chat.router)
app.include_router(websocket.router)

@app.get("/api/health", tags=["health"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status":"ok","database":"connected"}



