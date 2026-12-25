"""Приложение Flask и общий для web/worker экземпляр Celery."""

from celery import Celery, Task
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from settings import CELERY_BROKER_URL, CELERY_RESULT_BACKEND, Config

app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)


class FlaskTask(Task):
    """Открывать контекст Flask в процессе, который выполняет задачу."""

    def __call__(self, *args, **kwargs):
        with app.app_context():
            return self.run(*args, **kwargs)


celery = Celery(app.name, task_cls=FlaskTask)
celery.conf.update(
    broker_url=CELERY_BROKER_URL,
    result_backend=CELERY_RESULT_BACKEND,
    task_track_started=True,
    result_expires=None,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    task_publish_retry=False,
    broker_connection_timeout=2,
    broker_transport_options={'confirm_publish': True},
    worker_prefetch_multiplier=1,
    event_queue_exclusive=True,
    control_queue_exclusive=True,
    database_engine_options={'pool_pre_ping': True},
)

# Регистрация зависит от уже созданных app, db и celery.
from . import api_views, cli, errors, uploads, views  # noqa: E402, F401
