"""Общие настройки Flask и worker из переменных окружения."""

import os
from pathlib import Path

DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg://yacut:yacut-local@postgres/yacut')
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'amqp://yacut:yacut-local@rabbitmq:5672//')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', f'db+{DATABASE_URL}')
DISK_API_URL = os.getenv('DISK_API_URL', 'https://cloud-api.yandex.net/v1/disk').rstrip('/')
DISK_TOKEN = os.getenv('DISK_TOKEN', '')
UPLOAD_ROOT = Path(os.getenv('UPLOAD_ROOT', '/data/uploads')).resolve()
MAX_FILES = 5
MAX_FILE_SIZE = 2 * 1024 * 1024
FILE_CONCURRENCY = 2
RESERVED_IDS = {'files', 'health', 'tasks', 'api', 'static'}


class Config:
    """Настройки локального учебного приложения."""

    SECRET_KEY = os.getenv('SECRET_KEY', 'local-training-change-before-sharing')
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}
    MAX_CONTENT_LENGTH = 12 * 1024 * 1024
