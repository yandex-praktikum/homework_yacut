"""Поиск и создание коротких ссылок для формы, API и фоновой загрузки."""


def find_link(short_id):
    """Найдите запись URLMap по полю short; если её нет, верните None."""
    raise NotImplementedError('Реализуйте поиск короткой ссылки в базе данных.')


def create_link(original, custom_id=None, **fields):
    """Проверьте адрес и создайте запись URLMap с уникальным коротким именем."""
    raise NotImplementedError('Реализуйте проверку адреса и создание уникальной короткой ссылки.')
