"""Ошибки API возвращаются в JSON, страницы — в HTML."""

from flask import jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from . import app, db


@app.errorhandler(HTTPException)
def http_error(error):
    if request.path.startswith('/api/'):
        return jsonify(error={'code': 'http_error', 'message': error.name}), error.code
    return render_template('error.html', code=error.code, message=error.name), error.code


@app.errorhandler(500)
def server_error(error):
    db.session.rollback()
    message = 'Не удалось обработать запрос. Попробуйте позже.'
    if request.path.startswith('/api/'):
        return jsonify(error={'code': 'server_error', 'message': message}), 500
    return render_template('error.html', code=500, message=message), 500


@app.errorhandler(NotImplementedError)
def unfinished(error):
    """Сообщить, что запрошенная операция ещё не реализована."""
    message = str(error)
    if request.path.startswith('/api/'):
        return jsonify(error={'code': 'not_implemented', 'message': message}), 501
    return render_template('error.html', code=501, message=message), 501
