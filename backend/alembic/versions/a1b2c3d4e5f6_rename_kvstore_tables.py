"""rename kvstore tables to kvstore_ prefix

Revision ID: a1b2c3d4e5f6
Revises: fb5f8cbb0f3c
Create Date: 2026-07-04 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'fb5f8cbb0f3c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 重命名表：添加 kvstore_ 前缀
    op.rename_table('spaces', 'kvstore_spaces')
    op.rename_table('kv_entries', 'kvstore_kv_entries')

    # 重命名唯一约束
    op.drop_constraint('uq_space_user_name', 'kvstore_spaces', type_='unique')
    op.create_unique_constraint('uq_kvstore_space_user_name', 'kvstore_spaces', ['user_id', 'name'])

    op.drop_constraint('uq_kv_space_key', 'kvstore_kv_entries', type_='unique')
    op.create_unique_constraint('uq_kvstore_kv_space_key', 'kvstore_kv_entries', ['space_id', 'key'])


def downgrade() -> None:
    op.drop_constraint('uq_kvstore_kv_space_key', 'kvstore_kv_entries', type_='unique')
    op.create_unique_constraint('uq_kv_space_key', 'kvstore_kv_entries', ['space_id', 'key'])

    op.drop_constraint('uq_kvstore_space_user_name', 'kvstore_spaces', type_='unique')
    op.create_unique_constraint('uq_space_user_name', 'kvstore_spaces', ['user_id', 'name'])

    op.rename_table('kvstore_kv_entries', 'kv_entries')
    op.rename_table('kvstore_spaces', 'spaces')
