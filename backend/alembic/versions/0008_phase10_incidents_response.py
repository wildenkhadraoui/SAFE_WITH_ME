"""Phase 10 SOC incident cases, chronological timeline, and simulated response actions.

Revision ID: 0008_phase10_incidents_response
Revises: 0007_phase8_auth_rbac
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_phase10_incidents_response"
down_revision: str | None = "0007_phase8_auth_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "incident_cases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=80), nullable=False, server_default="intrusion"),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="new"),
        sa.Column("owner_username", sa.String(length=64), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False, server_default="system"),
        sa.Column("correlated_incident_id", sa.String(length=36), nullable=True),
        sa.Column("alert_ids", sa.JSON(), nullable=False),
        sa.Column("event_ids", sa.JSON(), nullable=False),
        sa.Column("mitre_technique_ids", sa.JSON(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("evidence_items", sa.JSON(), nullable=False),
        sa.Column("ai_summary", sa.JSON(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("data_origin", sa.String(length=24), nullable=False, server_default="operational"),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["correlated_incident_id"], ["correlated_incidents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incident_cases_title", "incident_cases", ["title"], unique=False)
    op.create_index("ix_incident_cases_category", "incident_cases", ["category"], unique=False)
    op.create_index("ix_incident_cases_severity", "incident_cases", ["severity"], unique=False)
    op.create_index("ix_incident_cases_status", "incident_cases", ["status"], unique=False)
    op.create_index("ix_incident_cases_owner_username", "incident_cases", ["owner_username"], unique=False)
    op.create_index("ix_incident_cases_data_origin", "incident_cases", ["data_origin"], unique=False)
    op.create_index("ix_incident_cases_correlated_incident_id", "incident_cases", ["correlated_incident_id"], unique=False)
    op.create_index("ix_incident_cases_status_severity", "incident_cases", ["status", "severity"], unique=False)

    op.create_table(
        "incident_activities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("incident_id", sa.String(length=36), nullable=False),
        sa.Column("activity_type", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False, server_default="analyst"),
        sa.Column("actor", sa.String(length=80), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incident_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incident_activities_incident_id", "incident_activities", ["incident_id"], unique=False)
    op.create_index("ix_incident_activities_activity_type", "incident_activities", ["activity_type"], unique=False)
    op.create_index("ix_incident_activities_inc_time", "incident_activities", ["incident_id", "created_at"], unique=False)

    op.create_table(
        "response_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("incident_id", sa.String(length=36), nullable=False),
        sa.Column("action_type", sa.String(length=40), nullable=False),
        sa.Column("target", sa.String(length=255), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_approval"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("execution_mode", sa.String(length=24), nullable=False, server_default="SIMULATED"),
        sa.Column("requested_by", sa.String(length=80), nullable=False),
        sa.Column("approved_by", sa.String(length=80), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("simulated_result", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incident_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_response_actions_incident_id", "response_actions", ["incident_id"], unique=False)
    op.create_index("ix_response_actions_status", "response_actions", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_response_actions_status", table_name="response_actions")
    op.drop_index("ix_response_actions_incident_id", table_name="response_actions")
    op.drop_table("response_actions")

    op.drop_index("ix_incident_activities_inc_time", table_name="incident_activities")
    op.drop_index("ix_incident_activities_activity_type", table_name="incident_activities")
    op.drop_index("ix_incident_activities_incident_id", table_name="incident_activities")
    op.drop_table("incident_activities")

    op.drop_index("ix_incident_cases_status_severity", table_name="incident_cases")
    op.drop_index("ix_incident_cases_correlated_incident_id", table_name="incident_cases")
    op.drop_index("ix_incident_cases_data_origin", table_name="incident_cases")
    op.drop_index("ix_incident_cases_owner_username", table_name="incident_cases")
    op.drop_index("ix_incident_cases_status", table_name="incident_cases")
    op.drop_index("ix_incident_cases_severity", table_name="incident_cases")
    op.drop_index("ix_incident_cases_category", table_name="incident_cases")
    op.drop_index("ix_incident_cases_title", table_name="incident_cases")
    op.drop_table("incident_cases")
