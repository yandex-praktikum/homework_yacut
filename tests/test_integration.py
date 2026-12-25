"""Сквозные проверки настоящих web/broker/worker/PostgreSQL и HTTP-мока."""

import hashlib
import json
import re
import time
from http.client import HTTPConnection
from io import BytesIO
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from yacut import app, db
from yacut.models import Job, URLMap
from yacut.storage import folder_for
from yacut.tasks import upload

BASE = 'http://web:8000'
MOCK = 'http://disk-mock:8080'


def http(path, method='GET', data=None, headers=None, base=BASE):
    request = Request(base + path, data=data, method=method, headers=headers or {})
    try:
        response = urlopen(request, timeout=20)
    except HTTPError as error:
        response = error
    body = response.read()
    if 'application/json' in response.headers.get('Content-Type', ''):
        body = json.loads(body)
    return response.status, body


def post_files(items, suffix=''):
    boundary = uuid4().hex
    parts = []
    for name, body in items:
        parts.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; '
                f'name="files"; filename="{name}"\r\n'
                'Content-Type: application/octet-stream\r\n\r\n'
            ).encode()
        )
        parts.extend([body, b'\r\n'])
    parts.append(f'--{boundary}--\r\n'.encode())
    return http(
        '/api/uploads/' + suffix, 'POST', b''.join(parts), {'Content-Type': f'multipart/form-data; boundary={boundary}'}
    )


def wait_result(task_id, timeout=35):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        code, body = http(f'/api/tasks/{task_id}/')
        assert code == 200, body
        if body['state'] in ('SUCCESS', 'FAILURE'):
            return body
        time.sleep(0.2)
    raise AssertionError(f'Task {task_id} not complete: {body}')


def count_links(task_id):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(URLMap).filter_by(job_id=task_id))


@pytest.fixture(autouse=True)
def reset_mock():
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        code, _ = http('/control/reset', 'POST', base=MOCK)
        if code == 200:
            return
        time.sleep(0.2)
    raise AssertionError('Mock still has active requests')


def test_returns_before_work_finishes_and_limits_concurrency():
    bodies = [bytes([i]) * (100 + i) for i in range(5)]
    code, accepted = post_files([(f'hold-{i}.bin', b) for i, b in enumerate(bodies)])
    assert code == 202, accepted
    task_id = accepted['task_id']
    # Worker блокирован управляемым событием: ответ уже получен.
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        _, stats = http('/control/stats', base=MOCK)
        if stats['active'] == 2:
            break
        time.sleep(0.1)
    assert stats['active'] == 2
    assert http(accepted['status_url'])[1]['state'] == 'STARTED'
    assert folder_for(task_id).exists()
    assert http('/files')[0] == 200
    http('/control/release', 'POST', base=MOCK)
    result = wait_result(task_id)
    assert result['result']['summary'] == {'total': 5, 'succeeded': 5, 'failed': 0}
    for item, expected in zip(result['result']['files'], bodies):
        assert urlopen(item['short_url']).read() == expected
    _, stats = http('/control/stats', base=MOCK)
    assert stats['peak'] == 2
    assert sorted(v['sha256'] for v in stats['files'].values()) == sorted(hashlib.sha256(b).hexdigest() for b in bodies)
    assert not folder_for(task_id).exists()
    assert count_links(task_id) == 5
    assert http(accepted['status_url'])[1] == result
    assert count_links(task_id) == 5
    assert b'\xd0\x9e\xd0\xb1\xd0\xbd\xd0\xbe\xd0\xb2\xd0\xb8\xd1\x82\xd1\x8c' in http(accepted['page_url'])[1]


@pytest.mark.parametrize(
    'names,outcome,successes',
    [
        (['normal.txt', 'fail-one.txt', 'ещё.txt'], 'partial', 2),
        (['fail-one.txt', 'fail-two.txt'], 'error', 0),
        (['badjson-one.txt'], 'error', 0),
        (['timeout-one.txt'], 'error', 0),
    ],
)
def test_file_failures_are_reports(names, outcome, successes):
    code, accepted = post_files([(name, b'example') for name in names])
    assert code == 202
    result = wait_result(accepted['task_id'])
    assert result['state'] == 'SUCCESS'
    assert result['result']['outcome'] == outcome
    assert result['result']['summary']['succeeded'] == successes
    assert [f['name'] for f in result['result']['files']] == names
    assert count_links(accepted['task_id']) == successes
    assert not folder_for(accepted['task_id']).exists()


def test_unhandled_failure_is_not_a_file_report():
    task_id = str(uuid4())
    with app.app_context():
        db.session.add(Job(id=task_id, submission='accepted'))
        db.session.commit()
    folder_for(task_id).mkdir(parents=True)
    # Файл утрачен до запуска worker: настоящая ошибка файлового I/O.
    upload.apply_async(args=[[{'name': 'missing.txt', 'size': 7}]], task_id=task_id)
    code, accepted = 202, {'task_id': task_id}
    assert code == 202
    result = wait_result(accepted['task_id'])
    assert result['state'] == 'FAILURE'
    assert result['result'] is None
    assert result['error']['code'] == 'task_failed'
    assert 'RuntimeError' not in json.dumps(result)
    assert not folder_for(accepted['task_id']).exists()
    assert http('/health')[0] == 200
    _, next_task = post_files([('ok.txt', b'ok')])
    assert wait_result(next_task['task_id'])['state'] == 'SUCCESS'


def test_unknown_task():
    assert http(f'/api/tasks/{uuid4()}/')[0] == 404
    assert http('/api/tasks/not-a-uuid/')[0] == 404


@pytest.mark.parametrize('name,code', [
    ('bad-url-one.txt', 'invalid_response'),
    ('broken-url-one.txt', 'invalid_response'),
    ('bad-href-one.txt', 'invalid_response'),
    ('spaced-url-one.txt', 'invalid_response'),
    ('port-url-one.txt', 'invalid_response'),
    ('long-url-one.txt', 'invalid_response'),
    ('redirect-one.txt', 'upload_error'),
])
def test_bad_external_address_is_a_file_error(name, code):
    status, accepted = post_files([(name, b'example'), ('normal.txt', b'ok')])
    assert status == 202
    result = wait_result(accepted['task_id'])
    assert result['state'] == 'SUCCESS'
    assert result['result']['outcome'] == 'partial'
    assert result['result']['files'][0]['error']['code'] == code
    assert result['result']['files'][1]['status'] == 'success'
    assert count_links(accepted['task_id']) == 1
    assert not folder_for(accepted['task_id']).exists()
    _, stats = http('/control/stats', base=MOCK)
    assert not any(event['event'] == 'unexpected_redirect' for event in stats['events'])


@pytest.mark.parametrize(
    'items',
    [
        [],
        [('file.txt', b'a')] * 6,
        [('../escape.txt', b'a')],
        [('big.txt', b'a' * (2 * 1024 * 1024 + 1))],
    ],
)
def test_input_rejected_before_job(items):
    with app.app_context():
        count = db.session.scalar(select(func.count()).select_from(Job))
    assert post_files(items)[0] == 400
    with app.app_context():
        assert db.session.scalar(select(func.count()).select_from(Job)) == count


def test_request_size_limit():
    # Сервер вправе закрыть соединение до приёма огромного тела.
    connection = HTTPConnection('web', 8000, timeout=10)
    connection.putrequest('POST', '/api/uploads/')
    connection.putheader('Content-Type', 'application/octet-stream')
    connection.putheader('Content-Length', str(12 * 1024 * 1024 + 1))
    connection.endheaders()
    response = connection.getresponse()
    body = json.loads(response.read())
    assert response.status == 413
    assert body['error']['code'] == 'request_too_large'
    connection.close()


def test_duplicate_names_do_not_overwrite():
    _, accepted = post_files([('same.txt', b'first'), ('same.txt', b'second')])
    result = wait_result(accepted['task_id'])
    assert result['result']['summary']['succeeded'] == 2
    _, stats = http('/control/stats', base=MOCK)
    assert len(stats['files']) == 2
    assert len({f['sha256'] for f in stats['files'].values()}) == 2


def test_storage_202_waits_before_publication():
    _, accepted = post_files([('accepted-file.txt', b'pending bytes')])
    result = wait_result(accepted['task_id'])
    assert result['result']['outcome'] == 'success'
    assert urlopen(result['result']['files'][0]['short_url']).read() == b'pending bytes'


def test_file_size_boundary():
    _, accepted = post_files([('boundary.bin', b'x' * (2 * 1024 * 1024))])
    assert wait_result(accepted['task_id'])['result']['outcome'] == 'success'


def test_cleanup_command_refuses_pending_and_cleans_orphan():
    task_id = str(uuid4())
    folder_for(task_id).mkdir(parents=True)
    with app.app_context():
        db.session.add(Job(id=task_id, submission='accepted'))
        db.session.commit()
    runner = app.test_cli_runner()
    response = runner.invoke(args=['cleanup-files', '--task-id', task_id])
    assert response.exit_code != 0
    assert folder_for(task_id).exists()
    with app.app_context():
        job = db.session.get(Job, task_id)
        db.session.delete(job)
        db.session.commit()
    response = runner.invoke(args=['cleanup-files', '--task-id', task_id])
    assert response.exit_code == 0
    assert not folder_for(task_id).exists()


def test_shortener_basics():
    short_id = uuid4().hex[:12]
    payload = json.dumps({'url': 'https://example.org/check', 'custom_id': short_id}).encode()
    code, body = http('/api/id/', 'POST', payload, {'Content-Type': 'application/json'})
    assert code == 201
    assert http(f'/api/id/{short_id}/') == (200, {'url': 'https://example.org/check'})
    assert http('/api/id/', 'POST', payload, {'Content-Type': 'application/json'})[0] == 400


def test_html_form_submits_and_redirects():
    client = app.test_client()
    page = client.get('/files')
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)
    response = client.post(
        '/files',
        data={
            'csrf_token': token,
            'files': (BytesIO(b'from HTML form'), 'form.txt'),
        },
    )
    assert response.status_code == 303
    task_id = response.location.strip('/').split('/')[-1]
    assert wait_result(task_id)['result']['outcome'] == 'success'
    assert client.get(response.location).status_code == 200


def test_empty_file_is_allowed():
    code, accepted = post_files([('empty.txt', b'')])
    assert code == 202
    result = wait_result(accepted['task_id'])
    assert result['result']['outcome'] == 'success'
    assert urlopen(result['result']['files'][0]['short_url']).read() == b''


def test_public_url_may_appear_after_publication():
    code, accepted = post_files([('delayed-public-file.txt', b'published later')])
    assert code == 202
    result = wait_result(accepted['task_id'])
    assert result['result']['outcome'] == 'success'
    assert urlopen(result['result']['files'][0]['short_url']).read() == b'published later'
