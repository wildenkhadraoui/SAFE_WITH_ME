"""Phase 2 security telemetry tables (agents, security_events).

Revision ID: 0002_phase2_telemetry
Revises: 0001_phase1_foundation
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_phase2_telemetry"
down_revision: str | None = "0001_phase1_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("external_id", sa.String(length=100), nullable=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("hostname", sa.String(length=255), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("os_name", sa.String(length=120), nullable=True),
        sa.Column("os_version", sa.String(length=120), nullable=True),
        sa.Column("source_system", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="unknown"),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("agent_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agents_external_id", "agents", ["external_id"], unique=False)
    op.create_index("ix_agents_hostname", "agents", ["hostname"], unique=True)
    op.create_index("ix_agents_source_system", "agents", ["source_system"], unique=False)
    op.create_index("ix_agents_status", "agents", ["status"], unique=False)

    op.create_table(
        "security_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("event_hash", sa.String(length=64), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_system", sa.String(length=50), nullable=False),
        sa.Column("hostname", sa.String(length=255), nullable=True),
        sa.Column("source_ip", sa.String(length=64), nullable=True),
        sa.Column("destination_ip", sa.String(length=64), nullable=True),
        sa.Column("source_port", sa.Integer(), nullable=True),
        sa.Column("destination_port", sa.Integer(), nullable=True),
        sa.Column("protocol", sa.String(length=32), nullable=True),
        sa.Column("username", sa.String(length=150), nullable=True),
        sa.Column("process_name", sa.String(length=255), nullable=True),
        sa.Column("process_id", sa.Integer(), nullable=True),
        sa.Column("event_category", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("severity_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rule_id", sa.String(length=100), nullable=True),
        sa.Column("mitre_info", sa.JSON(), nullable=False),
        sa.Column("event_metadata", sa.JSON(), nullable=False),
        sa.Column("raw_event", sa.JSON(), nullable=False),
        sa.Column("data_origin", sa.String(length=24), nullable=False, server_default="real"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_security_events_event_hash", "security_events", ["event_hash"], unique=True)
    op.create_index("ix_security_events_agent_id", "security_events", ["agent_id"], unique=False)
    op.create_index("ix_security_events_timestamp", "security_events", ["timestamp"], unique=False)
    op.create_index("ix_security_events_source_system", "security_events", ["source_system"], unique=False)
    op.create_index("ix_security_events_hostname", "security_events", ["hostname"], unique=False)
    op.create_index("ix_security_events_source_ip", "security_events", ["source_ip"], unique=False)
    op.create_index("ix_security_events_destination_ip", "security_events", ["destination_ip"], unique=False)
    op.create_index("ix_security_events_username", "security_events", ["username"], unique=False)
    op.create_index("ix_security_events_event_category", "security_events", ["event_category"], unique=False)
    op.create_index("ix_security_events_severity", "security_events", ["severity"], unique=False)
    op.create_index("ix_security_events_rule_id", "security_events", ["rule_id"], unique=False)
    op.create_index("ix_security_events_data_origin", "security_events", ["data_origin"], unique=False)
    op.create_index("ix_security_events_is_synthetic", "security_events", ["is_synthetic"], unique=False)
    op.create_index(
        "ix_security_events_timestamp_severity",
        "security_events",
        ["timestamp", "severity"],
        unique=False,
    )
    op.create_index(
        "ix_security_events_source_category",
        "security_events",
        ["source_system", "event_category"],
        unique=False,
    )
    op.create_index(
        "ix_security_events_origin_timestamp",
        "security_events",
        ["data_origin", "timestamp"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_security_events_origin_timestamp", table_name="security_events")
    op.drop_index("ix_security_events_source_category", table_name="security_events")
    op.drop_index("ix_security_events_timestamp_severity", table_name="security_events")
    op.drop_index("ix_security_events_is_synthetic", table_name="security_events")
    op.drop_index("ix_security_events_data_origin", table_name="security_events")
    op.drop_index("ix_security_events_rule_id", table_name="security_events")
    op.drop_index("ix_security_events_severity", table_name="security_events")
    op.drop_index("ix_security_events_event_category", table_name="security_events")
    op.drop_index("ix_security_events_username", table_name="security_events")
    op.drop_index("ix_security_events_destination_ip", table_name="security_events")
    op.drop_index("ix_security_events_source_ip", table_name="security_events")
    op.drop_index("ix_security_events_hostname", table_name="security_events")
    op.drop_index("ix_security_events_source_system", table_name="security_events")
    op.drop_index("ix_security_events_timestamp", table_name="security_events")
    op.drop_index("ix_security_events_agent_id", table_name="security_events")
    op.drop_index("ix_security_events_event_hash", table_name="security_events")
    op.drop_table("security_events")

    op.drop_index("ix_agents_status", table_name="agents")
    op.drop_index("ix_agents_source_system", table_name="agents")
    op.drop_index("ix_agents_hostname", table_name="agents")
    op.drop_index("ix_agents_external_id", table_name="agents")
    op.drop_table("agents")
