"""Эти проверки проходят до реализации задания."""

import pytest

from yacut import app
from yacut.forms import UploadForm

pytestmark = pytest.mark.starter


@pytest.mark.parametrize('path', ['/', '/files', '/health'])
def test_ready_pages(path):
    response = app.test_client().get(path)
    assert response.status_code == 200


def test_form_has_csrf_and_multiple_files():
    with app.test_request_context():
        form = UploadForm()
        assert form.csrf_token.current_token
        assert form.files.widget.multiple
