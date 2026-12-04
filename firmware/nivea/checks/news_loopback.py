"""Replay public NEWS fixtures through a temporary M8.6-03 Bridge and the firmware receiver."""

import datetime as dt
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def request(address, token):
    host, port = address
    with socket.create_connection(address, timeout=5) as stream:
        stream.sendall(f'GET /api/v1/news/rss HTTP/1.0\r\nHost: {host}:{port}\r\n'
                       f'Authorization: Bearer {token}\r\n\r\n'.encode('ascii'))
        raw = bytearray()
        while data := stream.recv(4096):
            raw.extend(data)
            assert len(raw) <= 32768 + 4096
        return bytes(raw)


def main():
    bridge_source, receiver, fixture = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    sys.path.insert(0, str(bridge_source))
    import bridge
    import news_source
    from test_m5 import loopback

    saved = json.loads(fixture.read_bytes())
    items = saved['items']
    updated = saved['updatedAt']
    collected = dt.datetime(2026, 12, 4, 9, tzinfo=dt.timezone.utc)
    validated = bridge.iso(collected)
    source = {'id': 'public-fixture', 'lastAttemptAt': validated, 'lastValidatedAt': validated}
    assert len(items) == 20 and updated
    store = bridge.Store()
    with loopback(store) as (address, token), TemporaryDirectory() as temp:
        assert request(address, 'invalid-token').startswith(b'HTTP/1.0 401')
        for name, state, cached, age, status in (
            ('live', 'ready', False, 0, 'live'),
            ('partial', 'partial_failure', True, 0, 'cached'),
            ('stale', 'ready', False, 5400, 'stale'),
        ):
            with patch.object(news_source, 'utc_now', return_value=collected):
                store.news = news_source.envelope(state=state, sources=[source], items=items,
                                                  checked_at=validated, updated_at=updated, using_cache=cached)
            with patch.object(bridge, 'now', return_value=collected + dt.timedelta(seconds=age)):
                response = request(address, token)
            headers, payload = response.split(b'\r\n\r\n', 1)
            body = json.loads(payload)
            assert headers.startswith(b'HTTP/1.0 200') and f'X-Nivea-Status: {status}'.encode() in headers, name
            assert len(payload) <= 32768 and body['updatedAt'] == updated and body['items'] == items
            result = subprocess.run([str(receiver), '--news-http', str(Path(temp) / f'{name}.json'), name],
                                    input=response, capture_output=True, timeout=12)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors='replace'))
            print(result.stdout.decode().strip())


if __name__ == '__main__':
    main()
