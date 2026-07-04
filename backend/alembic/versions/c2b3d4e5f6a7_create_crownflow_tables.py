"""create crownflow tables

Revision ID: c2b3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-07-04 19:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c2b3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'crownflow_categories',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(50), nullable=False),
        sa.Column('icon', sa.String(10), nullable=True),
        sa.Column('color', sa.String(7), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_crownflow_category_name'),
    )

    op.create_table(
        'crownflow_members',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('reminder_days', sa.Integer(), nullable=False, server_default='7'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_crownflow_members_category_id', 'crownflow_members', ['category_id'])

    op.create_table(
        'crownflow_subscriptions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('member_id', sa.Integer(), nullable=False),
        sa.Column('level', sa.String(50), nullable=True),
        sa.Column('price', sa.Numeric(10, 2), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False, server_default='CNY'),
        sa.Column('billing_cycle', sa.String(20), nullable=False),
        sa.Column('custom_days', sa.Integer(), nullable=True),
        sa.Column('start_date', sa.String(10), nullable=False),
        sa.Column('end_date', sa.String(10), nullable=False),
        sa.Column('channel', sa.String(50), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('member_id', 'level', 'start_date', name='uq_crownflow_sub_member_level_start'),
    )
    op.create_index('ix_crownflow_subscriptions_member_id', 'crownflow_subscriptions', ['member_id'])
    op.create_index('ix_crownflow_subscriptions_start_date', 'crownflow_subscriptions', ['start_date'])
    op.create_index('ix_crownflow_subscriptions_end_date', 'crownflow_subscriptions', ['end_date'])


def downgrade() -> None:
    op.drop_index('ix_crownflow_subscriptions_end_date', table_name='crownflow_subscriptions')
    op.drop_index('ix_crownflow_subscriptions_start_date', table_name='crownflow_subscriptions')
    op.drop_index('ix_crownflow_subscriptions_member_id', table_name='crownflow_subscriptions')
    op.drop_table('crownflow_subscriptions')
    op.drop_index('ix_crownflow_members_category_id', table_name='crownflow_members')
    op.drop_table('crownflow_members')
    op.drop_table('crownflow_categories')
