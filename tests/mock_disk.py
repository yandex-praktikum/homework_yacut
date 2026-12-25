"""Управляемый HTTP-имитатор; для локальных интеграционных тестов."""

import asyncio
import base64
import hashlib
import time

from aiohttp import web

files = {}
events = []
active = 0
peak = 0
released = asyncio.Event()


def key(path):
    return base64.urlsafe_b64encode(path.encode()).decode().rstrip('=')


async def upload_url(request):
    path = request.query['path']
    if request.headers.get('Authorization') != 'OAuth local-mock-token':
        return web.json_response({'error': 'Unauthorized'}, status=401)
    if 'fail-' in path:
        return web.json_response({'error': 'DiskResourceNotFoundError'}, status=404)
    if 'bad-href-' in path:
        return web.json_response({'href': 'http://['})
    item_key = key(path)
    files[item_key] = {'path': path, 'body': b'', 'published': False}
    return web.json_response({'href': f'http://disk-mock:8080/upload/{item_key}', 'method': 'PUT', 'templated': False})


async def put_file(request):
    global active, peak
    item_key = request.match_info['key']
    item = files[item_key]
    assert 'Authorization' not in request.headers
    if 'redirect-' in item['path']:
        return web.Response(status=307, headers={'Location': f'/redirect-target/{item_key}'})
    active += 1
    peak = max(peak, active)
    events.append({'event': 'start', 'key': item_key, 'time': time.monotonic()})
    try:
        if 'hold-' in item['path']:
            await released.wait()
        if 'timeout-' in item['path']:
            await asyncio.sleep(12)
        await asyncio.sleep(0.2)
        item['body'] = await request.read()
        if 'accepted-' in item['path']:
            item['ready_at'] = time.monotonic() + 0.5
            return web.Response(status=202)
        return web.Response(status=201)
    finally:
        active -= 1
        events.append({'event': 'end', 'key': item_key, 'time': time.monotonic()})


async def download_url(request):
    if request.headers.get('Authorization') != 'OAuth local-mock-token':
        return web.Response(status=401)
    item_key = key(request.query['path'])
    if item_key not in files:
        return web.Response(status=404)
    if 'badjson-' in files[item_key]['path']:
        return web.json_response({'unexpected': True})
    return web.json_response({'href': f'http://disk-mock:8080/download/{item_key}', 'method': 'GET', 'templated': False})


async def publish(request):
    if request.headers.get('Authorization') != 'OAuth local-mock-token':
        return web.Response(status=401)
    item_key = key(request.query['path'])
    if files[item_key].get('ready_at', 0) > time.monotonic():
        return web.Response(status=409)
    files[item_key]['published'] = True
    return web.json_response({'href': 'http://disk-mock:8080/v1/disk/resources', 'method': 'GET', 'templated': False})


async def metadata(request):
    item_key = key(request.query['path'])
    item = files[item_key]
    if item.get('ready_at', 0) > time.monotonic():
        return web.Response(status=404)
    if 'badjson-' in item['path']:
        return web.json_response({'unexpected': True})
    data = {'path': item['path'], 'size': len(item['body'])}
    if 'delayed-public-' in item['path']:
        item['metadata_reads'] = item.get('metadata_reads', 0) + 1
        if item['metadata_reads'] <= 2:
            return web.json_response(data)
    if item['published']:
        data['public_url'] = f'http://disk-mock:8080/public/{item_key}'
        if 'bad-url-' in item['path']:
            data['public_url'] = 'not-a-url'
        if 'broken-url-' in item['path']:
            data['public_url'] = 'http://['
        if 'spaced-url-' in item['path']:
            data['public_url'] = ' https://example.org'
        if 'port-url-' in item['path']:
            data['public_url'] = 'http://example.org:bad'
        if 'long-url-' in item['path']:
            data['public_url'] = 'https://example.org/' + 'x' * 1024
    return web.json_response(data)


async def redirected_upload(request):
    item = files[request.match_info['key']]
    item['body'] = await request.read()
    events.append({'event': 'unexpected_redirect'})
    return web.Response(status=201)


async def download(request):
    if request.path.startswith('/public/') and not files[request.match_info['key']]['published']:
        return web.Response(status=403)
    return web.Response(body=files[request.match_info['key']]['body'])


async def control(request):
    global peak
    action = request.match_info['action']
    if action == 'release':
        released.set()
    elif action == 'reset':
        if active:
            return web.Response(status=409)
        files.clear()
        events.clear()
        peak = 0
        released.clear()
    return web.json_response(
        {
            'active': active,
            'peak': peak,
            'events': events,
            'files': {
                k: {'path': v['path'], 'size': len(v['body']), 'sha256': hashlib.sha256(v['body']).hexdigest()}
                for k, v in files.items()
            },
        }
    )


app = web.Application(client_max_size=3 * 1024 * 1024)
app.router.add_get('/v1/disk/resources/upload', upload_url)
app.router.add_put('/upload/{key}', put_file)
app.router.add_put('/redirect-target/{key}', redirected_upload)
app.router.add_get('/v1/disk/resources/download', download_url)
app.router.add_put('/v1/disk/resources/publish', publish)
app.router.add_get('/v1/disk/resources', metadata)
app.router.add_get('/public/{key}', download)
app.router.add_get('/download/{key}', download)
app.router.add_route('*', '/control/{action}', control)
web.run_app(app, port=8080)
