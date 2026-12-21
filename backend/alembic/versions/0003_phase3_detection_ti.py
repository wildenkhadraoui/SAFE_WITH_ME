"""Phase 3 tables: mitre_techniques, detection_rules, alerts, correlated_incidents, threat_indicators.

Revision ID: 0003_phase3_detection_ti
Revises: 0002_phase2_telemetry
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_phase3_detection_ti"
down_revision: str | None = "0002_phase2_telemetry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mitre_techniques",
        sa.Column("technique_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("tactic", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("url", sa.String(length=255), nullable=False),
        sa.Column("data_source", sa.String(length=80), nullable=False, server_default="MITRE ATT&CK Enterprise"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("technique_id"),
    )
    op.create_index("ix_mitre_techniques_tactic", "mitre_techniques", ["tactic"], unique=False)

    op.create_table(
        "detection_rules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("rule_key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("required_fields", sa.JSON(), nullable=False),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("mitre_technique_ids", sa.JSON(), nullable=False),
        sa.Column("false_positive_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.75"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_detection_rules_rule_key", "detection_rules", ["rule_key"], unique=True)
    op.create_index("ix_detection_rules_enabled", "detection_rules", ["enabled"], unique=False)
    op.create_index("ix_detection_rules_severity", "detection_rules", ["severity"], unique=False)
    op.create_index("ix_detection_rules_category", "detection_rules", ["category"], unique=False)

    op.create_table(
        "alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("alert_hash", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=36), nullable=True),
        sa.Column("rule_key", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("severity_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("hostname", sa.String(length=255), nullable=True),
        sa.Column("source_ip", sa.String(length=64), nullable=True),
        sa.Column("destination_ip", sa.String(length=64), nullable=True),
        sa.Column("username", sa.String(length=150), nullable=True),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("mitre_mappings", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("event_ids", sa.JSON(), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("risk_breakdown", sa.JSON(), nullable=False),
        sa.Column("data_origin", sa.String(length=24), nullable=False, server_default="real"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["rule_id"], ["detection_rules.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alerts_alert_hash", "alerts", ["alert_hash"], unique=True)
    op.create_index("ix_alerts_rule_id", "alerts", ["rule_id"], unique=False)
    op.create_index("ix_alerts_rule_key", "alerts", ["rule_key"], unique=False)
    op.create_index("ix_alerts_severity", "alerts", ["severity"], unique=False)
    op.create_index("ix_alerts_status", "alerts", ["status"], unique=False)
    op.create_index("ix_alerts_hostname", "alerts", ["hostname"], unique=False)
    op.create_index("ix_alerts_source_ip", "alerts", ["source_ip"], unique=False)
    op.create_index("ix_alerts_destination_ip", "alerts", ["destination_ip"], unique=False)
    op.create_index("ix_alerts_username", "alerts", ["username"], unique=False)
    op.create_index("ix_alerts_first_seen_at", "alerts", ["first_seen_at"], unique=False)
    op.create_index("ix_alerts_last_seen_at", "alerts", ["last_seen_at"], unique=False)
    op.create_index("ix_alerts_risk_score", "alerts", ["risk_score"], unique=False)
    op.create_index("ix_alerts_data_origin", "alerts", ["data_origin"], unique=False)
    op.create_index("ix_alerts_is_synthetic", "alerts", ["is_synthetic"], unique=False)
    op.create_index("ix_alerts_severity_status", "alerts", ["severity", "status"], unique=False)
    op.create_index("ix_alerts_last_seen_risk", "alerts", ["last_seen_at", "risk_score"], unique=False)

    op.create_table(
        "correlated_incidents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("correlation_hash", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("risk_breakdown", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("affected_hosts", sa.JSON(), nullable=False),
        sa.Column("related_ips", sa.JSON(), nullable=False),
        sa.Column("related_users", sa.JSON(), nullable=False),
        sa.Column("alert_ids", sa.JSON(), nullable=False),
        sa.Column("event_ids", sa.JSON(), nullable=False),
        sa.Column("timeline", sa.JSON(), nullable=False),
        sa.Column("shared_indicators", sa.JSON(), nullable=False),
        sa.Column("correlation_reason", sa.Text(), nullable=False),
        sa.Column("window_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_origin", sa.String(length=24), nullable=False, server_default="real"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_correlated_incidents_correlation_hash", "correlated_incidents", ["correlation_hash"], unique=True)
    op.create_index("ix_correlated_incidents_severity", "correlated_incidents", ["severity"], unique=False)
    op.create_index("ix_correlated_incidents_risk_score", "correlated_incidents", ["risk_score"], unique=False)
    op.create_index("ix_correlated_incidents_status", "correlated_incidents", ["status"], unique=False)
    op.create_index("ix_correlated_incidents_first_seen_at", "correlated_incidents", ["first_seen_at"], unique=False)
    op.create_index("ix_correlated_incidents_last_seen_at", "correlated_incidents", ["last_seen_at"], unique=False)
    op.create_index("ix_correlated_incidents_data_origin", "correlated_incidents", ["data_origin"], unique=False)
    op.create_index("ix_correlated_incidents_is_synthetic", "correlated_incidents", ["is_synthetic"], unique=False)
    op.create_index("ix_correlated_severity_risk", "correlated_incidents", ["severity", "risk_score"], unique=False)

    op.create_table(
        "threat_indicators",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("indicator_type", sa.String(length=24), nullable=False),
        sa.Column("value", sa.String(length=512), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("threat_label", sa.String(length=160), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False, server_default="local_ioc_db"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("enrichment_cache", sa.JSON(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("indicator_type", "value", name="uq_threat_indicator_type_value"),
    )
    op.create_index("ix_threat_indicators_indicator_type", "threat_indicators", ["indicator_type"], unique=False)
    op.create_index("ix_threat_indicators_value", "threat_indicators", ["value"], unique=False)
    op.create_index("ix_threat_indicators_severity", "threat_indicators", ["severity"], unique=False)
    op.create_index("ix_threat_indicators_is_synthetic", "threat_indicators", ["is_synthetic"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_threat_indicators_is_synthetic", table_name="threat_indicators")
    op.drop_index("ix_threat_indicators_severity", table_name="threat_indicators")
    op.drop_index("ix_threat_indicators_value", table_name="threat_indicators")
    op.drop_index("ix_threat_indicators_indicator_type", table_name="threat_indicators")
    op.drop_table("threat_indicators")

    op.drop_index("ix_correlated_severity_risk", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_is_synthetic", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_data_origin", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_last_seen_at", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_first_seen_at", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_status", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_risk_score", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_severity", table_name="correlated_incidents")
    op.drop_index("ix_correlated_incidents_correlation_hash", table_name="correlated_incidents")
    op.drop_table("correlated_incidents")

    op.drop_index("ix_alerts_last_seen_risk", table_name="alerts")
    op.drop_index("ix_alerts_severity_status", table_name="alerts")
    op.drop_index("ix_alerts_is_synthetic", table_name="alerts")
    op.drop_index("ix_alerts_data_origin", table_name="alerts")
    op.drop_index("ix_alerts_risk_score", table_name="alerts")
    op.drop_index("ix_alerts_last_seen_at", table_name="alerts")
    op.drop_index("ix_alerts_first_seen_at", table_name="alerts")
    op.drop_index("ix_alerts_username", table_name="alerts")
    op.drop_index("ix_alerts_source_ip", table_name="alerts")
    op.drop_index("ix_alerts_destination_ip", table_name="alerts")
    op.drop_index("ix_alerts_hostname", table_name="alerts")
    op.drop_index("ix_alerts_status", table_name="alerts")
    op.drop_index("ix_alerts_severity", table_name="alerts")
    op.drop_index("ix_alerts_rule_key", table_name="alerts")
    op.drop_index("ix_alerts_rule_id", table_name="alerts")
    op.drop_index("ix_alerts_alert_hash", table_name="alerts")
    op.drop_table("alerts")

    op.drop_index("ix_detection_rules_category", table_name="detection_rules")
    op.drop_index("ix_detection_rules_severity", table_name="detection_rules")
    op.drop_index("ix_detection_rules_enabled", table_name="detection_rules")
    op.drop_index("ix_detection_rules_rule_key", table_name="detection_rules")
    op.drop_table("detection_rules")

    op.drop_index("ix_mitre_techniques_tactic", table_name="mitre_techniques")
    op.drop_table("mitre_techniques")
