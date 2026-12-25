"""Приём файлов во Flask, отправка задачи Celery и получение её состояния."""

from flask import jsonify
from werkzeug.exceptions import RequestEntityTooLarge

from . import app


@app.errorhandler(RequestEntityTooLarge)
def too_large(error):
    return jsonify(error={'code': 'request_too_large', 'message': 'Запрос превышает 12 Мб.'}), 413


@app.post('/api/uploads/')
def submit():
    """Примите файлы и отправьте одну задачу Celery на всю пачку."""
    raise NotImplementedError('Реализуйте проверку и сохранение файлов, затем отправку задачи Celery.')


def job_state(task_id):
    """Верните состояние задания по записи Job и результату Celery."""
    raise NotImplementedError('Реализуйте получение состояния и результата задачи Celery.')


@app.get('/api/tasks/<task_id>/')
def status(task_id):
    data = job_state(task_id)
    if data is None:
        return jsonify(error={'code': 'unknown_task', 'message': 'Задание не найдено.'}), 404
    return jsonify(data)
