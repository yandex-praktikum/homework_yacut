"""Запуск миграций с настройками того же PostgreSQL, что использует Flask."""

from alembic import context
from sqlalchemy import create_engine, pool

from settings import DATABASE_URL
from yacut import db

if context.is_offline_mode():
    context.configure(url=DATABASE_URL, target_metadata=db.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(DATABASE_URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=db.metadata)
        with context.begin_transaction():
            context.run_migrations()
