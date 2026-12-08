"""CallMate AI 2.0 Team B additive schema migration

Revision ID: 0001_callmate_2_0_schema
Revises:
Create Date: 2026-12-08 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


revision: str = "0001_callmate_2_0_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables(inspector: sa.Inspector) -> set[str]:
    return set(inspector.get_table_names())


def _existing_columns(inspector: sa.Inspector, table_name: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table_name)}


def upgrade() -> None:
    if context.is_offline_mode():
        tables: set[str] = {"communication_deliveries"}
        cd_cols: set[str] = set()
    else:
        bind = op.get_bind()
        inspector = sa.inspect(bind)
        tables = _existing_tables(inspector)
        cd_cols = _existing_columns(inspector, "communication_deliveries") if "communication_deliveries" in tables else set()

    if "pending_actions" not in tables:
        op.create_table(
            "pending_actions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column(
                "conversation_id",
                sa.Integer(),
                sa.ForeignKey("assistant_conversations.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("action_type", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING_CONFIRMATION"),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("idempotency_key", sa.String(length=128), nullable=True),
            sa.Column("result_json", sa.Text(), nullable=True),
            sa.Column("error_detail", sa.Text(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_pending_actions_user_id", "pending_actions", ["user_id"])
        op.create_index("ix_pending_actions_status", "pending_actions", ["status"])
        op.create_index("ix_pending_actions_action_type", "pending_actions", ["action_type"])
        op.create_index("ix_pending_actions_idempotency_key", "pending_actions", ["idempotency_key"])

    if "automation_rules" not in tables:
        op.create_table(
            "automation_rules",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("contact_id", sa.Integer(), sa.ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("message_id", sa.Integer(), sa.ForeignKey("messages.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("action_type", sa.String(length=16), nullable=False, server_default="CALL"),
            sa.Column("frequency", sa.String(length=16), nullable=False, server_default="daily"),
            sa.Column("run_time_local", sa.String(length=8), nullable=False, server_default="09:00"),
            sa.Column("day_of_week", sa.Integer(), nullable=True),
            sa.Column("day_of_month", sa.Integer(), nullable=True),
            sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
            sa.Column("calling_window_start", sa.String(length=8), nullable=False, server_default="08:00"),
            sa.Column("calling_window_end", sa.String(length=8), nullable=False, server_default="20:00"),
            sa.Column("language", sa.String(length=16), nullable=False, server_default="en-IN"),
            sa.Column("voice_identifier", sa.String(length=64), nullable=True),
            sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_run_key", sa.String(length=64), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_automation_rules_user_id", "automation_rules", ["user_id"])
        op.create_index("ix_automation_rules_next_run_at", "automation_rules", ["next_run_at"])
        op.create_index("ix_automation_rules_last_run_key", "automation_rules", ["last_run_key"])

    if "communication_deliveries" in tables:
        if "idempotency_key" not in cd_cols:
            op.add_column("communication_deliveries", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
            op.create_index("ix_communication_deliveries_idempotency_key", "communication_deliveries", ["idempotency_key"])
        if "retry_count" not in cd_cols:
            op.add_column("communication_deliveries", sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"))
        if "max_retries" not in cd_cols:
            op.add_column("communication_deliveries", sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"))


def downgrade() -> None:
    if context.is_offline_mode():
        tables = {"pending_actions", "automation_rules", "communication_deliveries"}
        cd_cols = {"idempotency_key", "retry_count", "max_retries"}
    else:
        bind = op.get_bind()
        inspector = sa.inspect(bind)
        tables = _existing_tables(inspector)
        cd_cols = _existing_columns(inspector, "communication_deliveries") if "communication_deliveries" in tables else set()

    if "communication_deliveries" in tables:
        with op.batch_alter_table("communication_deliveries") as batch_op:
            if "max_retries" in cd_cols:
                batch_op.drop_column("max_retries")
            if "retry_count" in cd_cols:
                batch_op.drop_column("retry_count")
            if "idempotency_key" in cd_cols:
                batch_op.drop_column("idempotency_key")

    if "automation_rules" in tables:
        op.drop_table("automation_rules")
    if "pending_actions" in tables:
        op.drop_table("pending_actions")
