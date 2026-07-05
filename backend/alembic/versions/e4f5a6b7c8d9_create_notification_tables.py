"""create notification tables

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
Create Date: 2026-07-05 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'e4f5a6b7c8d9'
down_revision: Union[str, None] = 'd3e4f5a6b7c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'notification_email_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('to_recipients', sa.Text(), nullable=False),
        sa.Column('cc_recipients', sa.Text(), nullable=True),
        sa.Column('bcc_recipients', sa.Text(), nullable=True),
        sa.Column('subject', sa.String(200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('content_type', sa.String(20), nullable=False, server_default='text/plain'),
        sa.Column('status', sa.String(10), nullable=False, server_default='pending'),
        sa.Column('message_id', sa.String(255), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('sent_by', sa.Integer(), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_notification_email_logs_status', 'notification_email_logs', ['status'])
    op.create_index('ix_notification_email_logs_sent_by', 'notification_email_logs', ['sent_by'])


def downgrade() -> None:
    op.drop_index('ix_notification_email_logs_sent_by', table_name='notification_email_logs')
    op.drop_index('ix_notification_email_logs_status', table_name='notification_email_logs')
    op.drop_table('notification_email_logs')
