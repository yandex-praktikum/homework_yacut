"""Отмена файловых операций и защита очистки незавершённых заданий."""

import asyncio
from threading import Event
from types import SimpleNamespace

import pytest

from yacut import app, celery, db, storage
from yacut.io_helpers import open_file, run_io
from yacut.models import Job

pytestmark = pytest.mark.starter


@pytest.mark.parametrize('stage', ['open', 'read'])
def test_cancel_waits_for_file_operation_and_closes_handle(stage):
    started, release = Event(), Event()
    events = []

    def pause():
        started.set()
        assert release.wait(3)
        events.append('operation_finished')

    class Handle:
        def read(self, size):
            pause()
            return b'x'

        def close(self):
            events.append('closed')

    class File:
        def open(self, mode):
            if stage == 'open':
                pause()
            return Handle()

    async def scenario():
        async def consume():
            async with open_file(File()) as handle:
                await run_io(handle.read, 1)

        task = asyncio.create_task(consume())
        try:
            assert await asyncio.to_thread(started.wait, 2)
            task.cancel()
            await asyncio.sleep(0.03)
            assert not task.done()
            assert 'closed' not in events
        finally:
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert events == ['operation_finished', 'closed']

    asyncio.run(scenario())


@pytest.mark.parametrize('form', ['canonical', 'hex', 'uppercase'])
def test_cleanup_preserves_pending_files_for_every_uuid_form(tmp_path, monkeypatch, form):
    task_id = 'abcdef12-1234-4123-8123-abcdef123456'
    value = {'canonical': task_id, 'hex': task_id.replace('-', ''), 'uppercase': task_id.upper()}[form]
    monkeypatch.setattr(storage, 'UPLOAD_ROOT', tmp_path)
    folder = storage.folder_for(task_id)
    folder.mkdir()
    (folder / '0').write_bytes(b'pending upload')
    job = Job(id=task_id, submission='accepted')
    monkeypatch.setattr(db.session, 'get', lambda model, key: job if key == task_id else None)
    monkeypatch.setattr(celery, 'AsyncResult', lambda key: SimpleNamespace(ready=lambda: False))
    result = app.test_cli_runner().invoke(args=['cleanup-files', '--task-id', value])
    assert result.exit_code != 0
    assert (folder / '0').read_bytes() == b'pending upload'
