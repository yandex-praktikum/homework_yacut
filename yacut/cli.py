"""Готовые служебные команды для локального запуска и уборки."""

import shutil
from pathlib import Path

import click
from alembic import command
from alembic.config import Config

from . import app, celery, db
from .models import Job
from .storage import folder_for


@app.cli.command('init-db')
def init_db():
    """Применить миграции и создать штатные таблицы backend Celery."""
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / 'alembic.ini'))
    command.upgrade(config, 'head')
    celery.backend.ResultSession().close()
    click.echo('Миграции применены, таблицы Celery готовы.')


@app.cli.command('cleanup-files')
@click.option('--task-id', required=True)
def cleanup_files(task_id):
    """Удалить только папку завершённого задания или папку без записи."""
    try:
        folder = folder_for(task_id)
    except ValueError:
        raise click.ClickException('Нужен корректный UUID задания.') from None
    job = db.session.get(Job, task_id)
    if job and job.submission != 'rejected' and not celery.AsyncResult(task_id).ready():
        raise click.ClickException('Задание может ожидать или выполняться; очистка запрещена.')
    if folder.exists():
        shutil.rmtree(folder)
    click.echo(f'Очищено: {task_id}')
