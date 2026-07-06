"""add crypto vault and user dek fields

Revision ID: e245273894cb
Revises: e4f5a6b7c8d9
Create Date: 2026-07-06 17:00:53.585125
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e245273894cb'
down_revision: Union[str, None] = 'e4f5a6b7c8d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'crypto_vault_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False),
        sa.Column('ciphertext', sa.String(length=4096), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_crypto_vault_records_user_id'), 'crypto_vault_records', ['user_id'], unique=False)
    op.add_column('users', sa.Column('crypto_dek', sa.String(length=512), nullable=True))
    op.add_column('users', sa.Column('crypto_salt', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'crypto_salt')
    op.drop_column('users', 'crypto_dek')
    op.drop_index(op.f('ix_crypto_vault_records_user_id'), table_name='crypto_vault_records')
    op.drop_table('crypto_vault_records')
