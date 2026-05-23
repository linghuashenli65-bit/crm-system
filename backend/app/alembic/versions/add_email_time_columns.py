"""添加用户邮件发送时间配置字段

Revision ID: add_email_time_columns
Revises:
Create Date: 2024-01-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'add_email_time_columns'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('user', sa.Column('daily_email_time', sa.String(length=10), nullable=True, server_default='09:00'))
    op.add_column('user', sa.Column('weekly_email_time', sa.String(length=10), nullable=True, server_default='09:00'))


def downgrade() -> None:
    op.drop_column('user', 'daily_email_time')
    op.drop_column('user', 'weekly_email_time')
