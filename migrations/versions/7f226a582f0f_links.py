"""Исходная схема сокращателя; сохранён идентификатор старой миграции."""

import sqlalchemy as sa
from alembic import op

revision = '7f226a582f0f'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'URL_map',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('original', sa.String(1024), nullable=False),
        sa.Column('short', sa.String(16), nullable=False, unique=True),
        sa.Column('timestamp', sa.DateTime()),
    )


def downgrade():
    op.drop_table('URL_map')
