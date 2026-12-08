"""Create missing ResolveAI tables and upgrade existing Phase 1-4 schemas safely.

Revision ID: 20261208_0001
Revises:
Create Date: 2026-12-08
"""

from alembic import op
import sqlalchemy as sa

from app import models  # noqa: F401 - register current schema
from app.database import Base

revision = "20261208_0001"
down_revision = None
branch_labels = None
depends_on = None


def _columns(bind, table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns(table_name)}


def _add_tenant_column(table_name: str) -> None:
    bind = op.get_bind()
    if "organization_id" not in _columns(bind, table_name):
        column = sa.Column("organization_id", sa.Integer(), nullable=False, server_default="1")
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table(table_name, recreate="always") as batch:
                batch.add_column(column)
                batch.create_foreign_key(
                    f"fk_{table_name}_organization_id_organizations",
                    "organizations",
                    ["organization_id"],
                    ["id"],
                    ondelete="CASCADE",
                )
        else:
            op.add_column(table_name, column)
            op.create_foreign_key(
                f"fk_{table_name}_organization_id_organizations",
                table_name,
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="CASCADE",
            )
    indexes = {index["name"] for index in sa.inspect(bind).get_indexes(table_name)}
    if f"ix_{table_name}_organization_id" not in indexes:
        op.create_index(f"ix_{table_name}_organization_id", table_name, ["organization_id"])


def _add_column_if_missing(table_name: str, column: sa.Column) -> None:
    if column.name not in _columns(op.get_bind(), table_name):
        op.add_column(table_name, column)


def upgrade() -> None:
    bind = op.get_bind()
    # create_all only creates absent tables; it never drops or rewrites existing data.
    Base.metadata.create_all(bind=bind)

    organizations = Base.metadata.tables["organizations"]
    if bind.execute(sa.select(organizations.c.id).where(organizations.c.id == 1)).first() is None:
        bind.execute(organizations.insert().values(id=1, name="ResolveAI"))

    _add_tenant_column("users")
    _add_tenant_column("teams")
    _add_tenant_column("tickets")

    if "created_by_id" not in _columns(bind, "tickets"):
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("tickets", recreate="always") as batch:
                batch.add_column(sa.Column("created_by_id", sa.Integer(), nullable=True))
                batch.create_foreign_key("fk_tickets_created_by_id_users", "users", ["created_by_id"], ["id"], ondelete="SET NULL")
        else:
            op.add_column("tickets", sa.Column("created_by_id", sa.Integer(), nullable=True))
            op.create_foreign_key("fk_tickets_created_by_id_users", "tickets", "users", ["created_by_id"], ["id"], ondelete="SET NULL")
    if "ix_tickets_created_by_id" not in {index["name"] for index in sa.inspect(bind).get_indexes("tickets")}:
        op.create_index("ix_tickets_created_by_id", "tickets", ["created_by_id"])

    _add_column_if_missing("tickets", sa.Column("ai_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))
    _add_column_if_missing("tickets", sa.Column("is_escalated", sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_column_if_missing("tickets", sa.Column("ai_failure_count", sa.Integer(), nullable=False, server_default="0"))
    _add_column_if_missing("tickets", sa.Column("escalation_reason", sa.String(500), nullable=True))
    _add_column_if_missing("messages", sa.Column("source_references", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))

    bind = op.get_bind()
    existing_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("tickets")}
    if "ix_tickets_status_updated" not in existing_indexes:
        op.create_index("ix_tickets_status_updated", "tickets", ["status", "updated_at"])


def downgrade() -> None:
    raise RuntimeError("This data-preserving baseline migration is intentionally irreversible. Back up data before any manual rollback.")
