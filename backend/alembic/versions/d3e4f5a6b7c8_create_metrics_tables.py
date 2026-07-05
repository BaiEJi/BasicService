"""create metrics tables

Revision ID: d3e4f5a6b7c8
Revises: c2b3d4e5f6a7
Create Date: 2026-07-04 23:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd3e4f5a6b7c8'
down_revision: Union[str, None] = 'c2b3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'metrics_alert_rules',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.String(500), nullable=True),
        sa.Column('metric', sa.String(200), nullable=False),
        sa.Column('condition', sa.String(20), nullable=False),
        sa.Column('duration', sa.String(10), nullable=False, server_default='5m'),
        sa.Column('cooldown', sa.String(10), nullable=False, server_default='10m'),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('severity', sa.String(10), nullable=False, server_default='warning'),
        sa.Column('channels', sa.String(200), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_metrics_alert_rule_name'),
    )

    op.create_table(
        'metrics_alert_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('rule_id', sa.Integer(), nullable=False),
        sa.Column('rule_name', sa.String(100), nullable=False),
        sa.Column('state', sa.String(10), nullable=False),
        sa.Column('value', sa.Numeric(20, 4), nullable=False),
        sa.Column('threshold', sa.Numeric(20, 4), nullable=False),
        sa.Column('severity', sa.String(10), nullable=False, server_default='warning'),
        sa.Column('fired_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_metrics_alert_events_rule_id', 'metrics_alert_events', ['rule_id'])

    op.create_table(
        'metrics_dashboards',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.String(500), nullable=True),
        sa.Column('time_range', sa.String(10), nullable=False, server_default='1h'),
        sa.Column('step', sa.String(10), nullable=False, server_default='1m'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_metrics_dashboard_name'),
    )

    op.create_table(
        'metrics_panels',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('dashboard_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(100), nullable=False),
        sa.Column('query', sa.Text(), nullable=False),
        sa.Column('chart_type', sa.String(10), nullable=False, server_default='line'),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_metrics_panels_dashboard_id', 'metrics_panels', ['dashboard_id'])


def downgrade() -> None:
    op.drop_index('ix_metrics_panels_dashboard_id', table_name='metrics_panels')
    op.drop_table('metrics_panels')
    op.drop_table('metrics_dashboards')
    op.drop_index('ix_metrics_alert_events_rule_id', table_name='metrics_alert_events')
    op.drop_table('metrics_alert_events')
    op.drop_table('metrics_alert_rules')
