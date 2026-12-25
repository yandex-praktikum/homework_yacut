"""Пути временных файлов задаются сервером, а не именем загрузки."""

from uuid import UUID

from settings import UPLOAD_ROOT


def folder_for(task_id):
    """Вернуть каталог одного задания, проверив формат UUID."""
    canonical = str(UUID(task_id))
    if canonical != task_id:
        raise ValueError('Нужен UUID в каноническом формате.')
    return UPLOAD_ROOT / canonical
