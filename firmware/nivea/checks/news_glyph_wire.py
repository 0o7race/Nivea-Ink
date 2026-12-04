"""Replay the supplied Traditional Chinese samples through an isolated Bridge handler."""

import datetime as dt
import json
from pathlib import Path
import socket
import sys
from unittest.mock import patch


root, wire_path = map(Path, sys.argv[1:])
sys.path.insert(0, str(root.resolve()))
import bridge
import news_source
from test_m5 import loopback


samples = json.loads(Path(__file__).with_name('news_glyph_samples.json').read_bytes())
stamp = dt.datetime(2026, 12, 4, 1, tzinfo=dt.timezone.utc)
iso = bridge.iso(stamp)
rows = [dict(row, source='BBC', category='World', language='zh-Hant', publishedAt=iso,
             url=f'https://example.invalid/{row["id"]}') for row in samples]
rows.append(dict(id='mixed', title='BBC 25%：' + rows[1]['title'], summary='News 10年，' + rows[2]['title']))
title, summary = '黃' * 159 + '勳', '國' * 179 + '變'
assert news_source.clean(title + '測', 160) == title
assert news_source.clean(summary + '試', 180) == summary
rows.extend([dict(id='at-limit', title=title, summary=summary),
             dict(id='title-too-long', title=title + '測'),
             dict(id='summary-too-long', title='BBC', summary=summary + '試')])
store = bridge.Store()
source = dict(id='supplied-bbc-fixture', lastAttemptAt=iso, lastValidatedAt=iso)
with patch.object(news_source, 'utc_now', return_value=stamp):
    store.news = news_source.envelope(state='ready', sources=[source], items=rows,
                                      checked_at=iso, updated_at=iso)
with patch.object(bridge, 'now', return_value=stamp), loopback(store) as (address, key):
    host, port = address
    with socket.create_connection(address, timeout=5) as stream:
        stream.sendall(f'GET /api/v1/news/rss HTTP/1.0\r\nHost: {host}:{port}\r\n'
                       f'Authorization: Bearer {key}\r\n\r\n'.encode('ascii'))
        raw = bytearray()
        while chunk := stream.recv(4096):
            raw.extend(chunk)
            assert len(raw) <= 32768 + 4096
headers, payload = bytes(raw).split(b'\r\n\r\n', 1)
assert headers.startswith(b'HTTP/1.0 200') and b'X-Nivea-Status: live' in headers
assert json.loads(payload)['items'] == rows
for row in rows[:3]:
    for field in ('title', 'summary'):
        if field in row:
            text = row[field]
            encoded = text.encode('utf-8')
            assert encoded in payload and '\ufffd' not in text and '?' not in text
            print('BRIDGE_JSON', row['id'], field, f'bytes={len(encoded)} scalars={len(text)} U+003F=0',
                  'utf8=' + encoded.hex(' '), 'codepoints=' + ' '.join(f'U+{ord(c):04X}' for c in text))
wire_path.write_bytes(raw)
print('PASS Bridge NEWS JSON, literal UTF-8, scalar-safe 160/180 limits')
