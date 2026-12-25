"""Спецификация и коллекция описывают одни и те же публичные операции."""

import json
from pathlib import Path

import pytest


@pytest.mark.starter
def test_specification_and_postman_match():
    root = Path(__file__).resolve().parents[1]
    spec = json.loads((root / 'openapi.yml').read_text(encoding='utf-8'))
    collection = json.loads((root / 'postman_collection/YaCUT.postman_collection.json').read_text(encoding='utf-8'))
    expected = {
        ('/api/id/', 'POST'),
        ('/api/id/{short_id}/', 'GET'),
        ('/api/uploads/', 'POST'),
        ('/api/tasks/{task_id}/', 'GET'),
    }
    declared = {(path, method.upper()) for path, operations in spec['paths'].items() for method in operations}
    assert declared == expected
    requests = set()
    for item in collection['item']:
        request = item['request']
        path = request['url'].removeprefix('{{base_url}}').replace('{{', '{').replace('}}', '}')
        requests.add((path, request['method']))
    assert requests == expected
