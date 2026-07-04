"""add api_token to users, rate_limit to spaces

Revision ID: f3f40881ca6b
Revises: ab7137b908c6
Create Date: 2026-07-03 15:12:21.235100
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3f40881ca6b'
down_revision: Union[str, None] = 'ab7137b908c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # spaces.rate_limit: 给已有行填默认值 100，然后设 NOT NULL
    op.add_column('spaces', sa.Column('rate_limit', sa.Integer(), nullable=True))
    op.execute("UPDATE spaces SET rate_limit = 100 WHERE rate_limit IS NULL")
    op.alter_column('spaces', 'rate_limit', nullable=False)

    # users.api_token: 给已有行填随机 token，然后设 NOT NULL
    op.add_column('users', sa.Column('api_token', sa.String(length=64), nullable=True))
    op.execute("UPDATE users SET api_token = replace(replace(md5(random()::text || clock_timestamp()::text), '/', '_'), '+', '-') WHERE api_token IS NULL")
    op.alter_column('users', 'api_token', nullable=False)
    op.create_index(op.f('ix_users_api_token'), 'users', ['api_token'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_users_api_token'), table_name='users')
    op.drop_column('users', 'api_token')
    op.drop_column('spaces', 'rate_limit')
