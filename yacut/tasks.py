"""Фоновая задача Celery: загрузка файлов, создание ссылок и очистка."""

from . import celery


@celery.task(bind=True, name='yacut.upload')
def upload(self, files):
    """Обработайте одну пачку файлов и верните итоговый отчёт."""
    raise NotImplementedError('Реализуйте задачу Celery: загрузку файлов, сохранение ссылок и очистку.')
