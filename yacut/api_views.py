"""Сохранённый публичный API сокращателя."""

from flask import jsonify, request, url_for

from . import app, db
from .links import create_link, find_link


@app.post('/api/id/')
def shorten():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify(message='Отсутствует тело запроса'), 400
    if 'url' not in data:
        return jsonify(message='"url" является обязательным полем!'), 400
    try:
        link = create_link(data['url'], data.get('custom_id'))
    except ValueError as error:
        return jsonify(message=str(error)), 400
    db.session.commit()
    return jsonify(url=link.original, short_link=url_for('follow', short_id=link.short, _external=True)), 201


@app.get('/api/id/<short_id>/')
def original(short_id):
    link = find_link(short_id)
    if link is None:
        return jsonify(message='Указанный id не найден'), 404
    return jsonify(url=link.original)
