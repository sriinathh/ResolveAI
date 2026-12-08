from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

class Base(DeclarativeBase): pass
connect_args={"check_same_thread":False} if settings.database_url.startswith("sqlite") else {}
engine=create_engine(settings.database_url,connect_args=connect_args,pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine,autoflush=False,autocommit=False,expire_on_commit=False)

def upgrade_ai_ticket_columns():
    existing={column["name"] for column in inspect(engine).get_columns("tickets")}
    additions={"ai_enabled":"BOOLEAN NOT NULL DEFAULT TRUE","is_escalated":"BOOLEAN NOT NULL DEFAULT FALSE","ai_failure_count":"INTEGER NOT NULL DEFAULT 0","escalation_reason":"VARCHAR(500)"}
    with engine.begin() as connection:
        for name,definition in additions.items():
            if name not in existing:connection.execute(text(f"ALTER TABLE tickets ADD COLUMN {name} {definition}"))

def upgrade_organization_columns():
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO organizations (id, name, created_at) VALUES (1, 'ResolveAI', CURRENT_TIMESTAMP) ON CONFLICT (id) DO NOTHING"))
        columns={column["name"] for column in inspect(engine).get_columns("users")}
        if "organization_id" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN organization_id INTEGER NOT NULL DEFAULT 1 REFERENCES organizations(id)"))
        connection.execute(text("UPDATE users SET organization_id = 1 WHERE organization_id IS NULL"))

def upgrade_ticket_team_organization_columns():
    with engine.begin() as connection:
        for table in ("teams", "tickets"):
            columns={column["name"] for column in inspect(engine).get_columns(table)}
            if "organization_id" not in columns:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN organization_id INTEGER NOT NULL DEFAULT 1 REFERENCES organizations(id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_teams_organization_id ON teams (organization_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_tickets_organization_id ON tickets (organization_id)"))

def upgrade_ticket_creator_column():
    with engine.begin() as connection:
        columns={column["name"] for column in inspect(engine).get_columns("tickets")}
        if "created_by_id" not in columns:
            connection.execute(text("ALTER TABLE tickets ADD COLUMN created_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_tickets_created_by_id ON tickets (created_by_id)"))

def upgrade_message_sources():
    columns={column["name"] for column in inspect(engine).get_columns("messages")}
    if "source_references" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE messages ADD COLUMN source_references JSON NOT NULL DEFAULT '[]'"))

def get_db():
    db=SessionLocal()
    try:yield db
    finally:db.close()
