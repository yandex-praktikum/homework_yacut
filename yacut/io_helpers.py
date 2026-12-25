"""Завершить начатую файловую операцию даже при отмене ожидающей корутины."""

import asyncio
from contextlib import asynccontextmanager


async def run_io(function, *args):
    operation = asyncio.create_task(asyncio.to_thread(function, *args))
    try:
        return await asyncio.shield(operation)
    except asyncio.CancelledError:
        try:
            await operation
        finally:
            raise


@asynccontextmanager
async def open_file(path):
    opening = asyncio.create_task(asyncio.to_thread(path.open, 'rb'))
    try:
        handle = await asyncio.shield(opening)
    except asyncio.CancelledError:
        handle = await opening
        await run_io(handle.close)
        raise
    try:
        yield handle
    finally:
        await run_io(handle.close)
