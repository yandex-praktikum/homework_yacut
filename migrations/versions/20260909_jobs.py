"""Добавить реестр заданий, сохранив существующие короткие ссылки."""

import sqlalchemy as sa
from alembic import op

revision = '20260909_jobs'
down_revision = '7f226a582f0f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'job',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('submission', sa.String(16), nullable=False),
        sa.Column('created', sa.DateTime(), server_default=sa.func.now()),
    )
    op.add_column('URL_map', sa.Column('job_id', sa.String(36)))
    op.add_column('URL_map', sa.Column('file_index', sa.Integer()))
    op.create_foreign_key('fk_link_job', 'URL_map', 'job', ['job_id'], ['id'])
    op.create_unique_constraint('uq_job_file', 'URL_map', ['job_id', 'file_index'])
    op.alter_column('URL_map', 'timestamp', server_default=sa.func.now())


def downgrade():
    op.alter_column('URL_map', 'timestamp', server_default=None)
    op.drop_constraint('uq_job_file', 'URL_map', type_='unique')
    op.drop_constraint('fk_link_job', 'URL_map', type_='foreignkey')
    op.drop_column('URL_map', 'file_index')
    op.drop_column('URL_map', 'job_id')
    op.drop_table('job')
