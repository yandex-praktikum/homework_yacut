"""Регрессия сокращателя, валидация форм и сохранность транзакций."""

from io import BytesIO
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from yacut import app, db
from yacut.links import create_link
from yacut.models import URLMap


@pytest.fixture
def client():
    """Каждый тест работает в транзакции PostgreSQL с откатом в конце."""
    with app.app_context():
        engine = db.engines[None]
        connection = engine.connect()
        transaction = connection.begin()
        db.engines[None] = connection
        old_csrf = app.config['WTF_CSRF_ENABLED'] if 'WTF_CSRF_ENABLED' in app.config else True
        app.config['WTF_CSRF_ENABLED'] = False
        try:
            yield app.test_client()
        finally:
            db.session.remove()
            transaction.rollback()
            connection.close()
            db.engines[None] = engine
            app.config['WTF_CSRF_ENABLED'] = old_csrf


def test_link_is_saved_and_redirects(client):
    short = uuid4().hex[:12]
    response = client.post('/api/id/', json={'url': 'https://example.com/path', 'custom_id': short})
    assert response.status_code == 201
    assert response.json == {'url': 'https://example.com/path', 'short_link': f'http://localhost/{short}'}
    assert client.get(f'/{short}').location == 'https://example.com/path'
    assert client.get(f'/api/id/{short}/').json == {'url': 'https://example.com/path'}
    assert db.session.scalar(select(URLMap).filter_by(short=short)).original == 'https://example.com/path'


@pytest.mark.parametrize('value', [None, '', 'valid16Chars1234'])
def test_optional_or_maximum_identifier(client, value):
    response = client.post('/api/id/', json={'url': 'https://example.com', 'custom_id': value})
    assert response.status_code == 201
    short = response.json['short_link'].rsplit('/', 1)[1]
    assert short.isascii() and short.isalnum()
    assert len(short) == (len(value) if value else 6)


@pytest.mark.parametrize('value', ['a' * 17, 'a-b', 'а', 'a b', '/', 12, [], {}, False])
def test_invalid_custom_id(client, value):
    response = client.post('/api/id/', json={'url': 'https://example.com', 'custom_id': value})
    assert response.status_code == 400
    assert response.json == {'message': 'Указано недопустимое имя для короткой ссылки'}


@pytest.mark.parametrize('value', ['files', 'health', 'tasks', 'api', 'static'])
def test_reserved_routes(client, value):
    response = client.post('/api/id/', json={'url': 'https://example.com', 'custom_id': value})
    assert response.status_code == 400
    assert response.json == {'message': 'Предложенный вариант короткой ссылки уже существует.'}


def test_duplicate_keeps_original(client):
    short = uuid4().hex[:12]
    client.post('/api/id/', json={'url': 'https://example.com/first', 'custom_id': short})
    response = client.post('/api/id/', json={'url': 'https://example.com/second', 'custom_id': short})
    assert response.status_code == 400
    assert response.json == {'message': 'Предложенный вариант короткой ссылки уже существует.'}
    assert client.get(f'/{short}').location == 'https://example.com/first'


@pytest.mark.parametrize('payload', [None, [], {}, 'text'])
def test_body_is_required(client, payload):
    response = client.post('/api/id/', json=payload)
    assert response.status_code == 400
    assert response.json == {'message': 'Отсутствует тело запроса'}


def test_url_is_required(client):
    response = client.post('/api/id/', json={'custom_id': 'example'})
    assert response.status_code == 400
    assert response.json == {'message': '"url" является обязательным полем!'}


@pytest.mark.parametrize('value', [None, '', 15, [], 'javascript:alert(1)', 'https://', 'https://exa mple.org'])
def test_invalid_url(client, value):
    response = client.post('/api/id/', json={'url': value})
    assert response.status_code == 400


def test_missing_link(client):
    assert client.get('/api/id/doesNotExistHere/').json == {'message': 'Указанный id не найден'}
    response = client.get('/doesNotExistHere')
    assert response.status_code == 404
    assert b'<html' in response.data


def test_form_creates_link(client):
    short = uuid4().hex[:12]
    response = client.post('/', data={'original_link': 'https://example.com', 'custom_id': short})
    assert response.status_code == 200
    assert f'href="http://localhost/{short}"' in response.text
    assert client.get(f'/{short}').status_code == 302


@pytest.mark.parametrize('short', ['invalid!', 'a' * 17, 'files'])
def test_form_rejects_invalid_identifier(client, short):
    before = db.session.scalar(select(func.count()).select_from(URLMap))
    client.post('/', data={'original_link': 'https://example.com', 'custom_id': short})
    after = db.session.scalar(select(func.count()).select_from(URLMap))
    assert before == after


def test_csrf_is_checked_for_both_forms(client):
    app.config['WTF_CSRF_ENABLED'] = True
    before = db.session.scalar(select(func.count()).select_from(URLMap))
    response = client.post('/', data={'original_link': 'https://example.com'})
    assert 'CSRF' in response.text
    assert db.session.scalar(select(func.count()).select_from(URLMap)) == before
    response = client.post('/files', data={'files': (BytesIO(b'data'), 'test.txt')})
    assert response.status_code == 400
    assert 'CSRF' in response.text


def test_generated_collision_is_retried(client, monkeypatch):
    create_link('https://example.com', 'AAAAAA')
    choices = iter('AAAAAABBBBBB')
    monkeypatch.setattr('secrets.choice', lambda alphabet: next(choices))
    response = client.post('/api/id/', json={'url': 'https://example.org'})
    assert response.status_code == 201
    assert not response.json['short_link'].endswith('/AAAAAA')
    assert client.get('/AAAAAA').location == 'https://example.com'
