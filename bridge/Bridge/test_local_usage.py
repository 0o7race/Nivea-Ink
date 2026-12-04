import datetime as dt
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import bridge
from test_m5 import loopback, wire


UTC = ZoneInfo('UTC')
SHANGHAI = ZoneInfo('Asia/Shanghai')
AT = dt.datetime(2026, 12, 4, 23, 5, tzinfo=UTC)


def event(when, total, last=None):
    info = {'total_token_usage': {'total_tokens': total}}
    if last is not None:
        info['last_token_usage'] = {'total_tokens': last}
    return {'type': 'event_msg', 'timestamp': when, 'payload': {'type': 'token_count', 'info': info}}


def write(path, sid, *rows, started='2026-12-03T22:00:00Z'):
    meta = {'type': 'session_meta', 'timestamp': started, 'payload': {'id': sid, 'timestamp': started}}
    path.write_text('\n'.join(map(json.dumps, (meta, *rows))) + '\n', encoding='utf-8')


class LocalUsageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        clock = patch.object(bridge, 'now', return_value=AT)
        clock.start()
        self.addCleanup(clock.stop)

    def scan(self, zone=UTC):
        return bridge.scan_local(self.root, zone)[2]

    def test_multiple_sessions_duplicate_events_and_rotated_log(self):
        initial = event('2026-12-04T18:00:00Z', 100, 10)
        increase = event('2026-12-04T18:01:00.123001Z', 130, 30)
        same_millisecond = event('2026-12-04T18:01:00.123002Z', 135, 5)
        write(self.root/'a.jsonl', 'a', initial, increase, increase, same_millisecond)
        write(self.root/'a-rotated.jsonl', 'a', increase, same_millisecond,
              event('2026-12-04T18:03:00Z', 135, 5))
        write(self.root/'b.jsonl', 'b', event('2026-12-04T19:00:00Z', 8, 8),
              event('2026-12-04T19:01:00Z', 18, 10), started='2026-12-04T19:00:00Z')
        data = self.scan()
        self.assertEqual(data['observedTodayTokens'], 53)
        self.assertEqual(data['observedTodayScope'], 'local_recent_observed_sessions')
        self.assertEqual(data['observedTodayDate'], '2026-12-04')
        self.assertEqual(data['observedTodayUpdatedAt'], bridge.iso(AT))

    def test_utc_day_is_independent_of_config_and_never_assumes_midnight_delta(self):
        write(self.root/'a.jsonl', 'a', event('2026-12-03T23:59:00Z', 100),
              event('2026-12-04T00:01:00Z', 125),  # No proof of which day owns this gap.
              event('2026-12-04T01:00:00Z', 150),
              event('2026-12-04T23:01:00Z', 180, 30))
        self.assertEqual(self.scan(SHANGHAI)['observedTodayTokens'], 55)
        self.assertEqual(self.scan()['observedTodayTokens'], 55)

    def test_cross_midnight_counts_only_last_reported_increment(self):
        write(self.root/'a.jsonl', 'a', event('2026-12-03T23:59:00Z', 100),
              event('2026-12-04T00:01:00Z', 170, 30))
        self.assertEqual(self.scan()['observedTodayTokens'], 30)

    def test_shared_history_across_session_ids_is_counted_once(self):
        initial = event('2026-12-04T19:00:00Z', 50)
        shared = event('2026-12-04T19:01:00.520001Z', 60, 10)
        write(self.root/'original.jsonl', 'original', initial, shared,
              event('2026-12-04T19:02:00Z', 70, 10))
        write(self.root/'fork.jsonl', 'fork', initial, shared,
              event('2026-12-04T19:03:00Z', 80, 20))
        self.assertEqual(self.scan()['observedTodayTokens'], 40)

    def test_missing_or_unproven_log_data_returns_null(self):
        self.assertIsNone(self.scan()['observedTodayTokens'])
        write(self.root/'a.jsonl', 'a', event('2026-12-04T19:00:00Z', 500, 10),
              event('2026-12-04T19:00:01Z', 500, 10),
              event('2026-12-04T19:00:02Z', 400, 10))
        data = self.scan()
        self.assertIsNone(data['observedTodayTokens'])
        self.assertIsNone(data['observedTodayUpdatedAt'])

    def test_limits_keep_only_proven_deltas_and_report_truncation(self):
        path = self.root/'a.jsonl'
        write(path, 'a', event('2026-12-04T19:00:00Z', 500, 10),
              {'padding': 'x' * 600}, event('2026-12-04T19:01:00Z', 600, 10),
              event('2026-12-04T19:02:00Z', 620, 20))
        write(self.root/'b.jsonl', 'b')
        # Select a one-file, two-event tail that begins exactly after a newline.
        content = path.read_bytes().splitlines(keepends=True)
        with patch.object(bridge, 'SESSION_FILE_LIMIT', 1), \
             patch.object(bridge, 'SESSION_TAIL_BYTES', sum(map(len, content[-2:]))):
            os.utime(path, (AT.timestamp(), AT.timestamp()))
            older = AT.timestamp() - 60
            os.utime(self.root/'b.jsonl', (older, older))
            data = self.scan()
        self.assertTrue(data['truncated'])
        self.assertEqual(data['files'], 1)
        self.assertEqual(data['observedTodayTokens'], 20)

    def test_bearer_snapshot_keeps_account_today_independent_and_expires_local_day(self):
        sessions = self.root/'sessions'
        sessions.mkdir()
        write(sessions/'a.jsonl', 'a', event('2026-12-04T19:00:00Z', 80),
              event('2026-12-04T19:01:00Z', 90))
        store = bridge.Store()
        bridge.collect_once(store, SimpleNamespace(codex_home=self.root, account=False), UTC)
        days = [{'startDate': (AT.date()-dt.timedelta(days=i)).isoformat(), 'tokens': 3} for i in range(7, 0, -1)]
        store.put(bridge.profile_packet({'summary': {'lifetimeTokens': 200}, 'dailyUsageBuckets': days}, UTC, AT))
        with loopback(store) as (addr, key):
            def read(path):
                return json.loads(wire(addr, key, path).split(b'\r\n\r\n', 1)[1])
            snapshot = read('snapshot')
            self.assertEqual(snapshot['localDiagnostic']['observedTodayTokens'], 10)
            account = read('codex/usage')['data']
            self.assertIsNone(account['today'])
            self.assertEqual((account['accountTotal'], account['last7Days']), (200, 21))
            self.assertNotIn('observedTodayTokens', account)
            with patch.object(bridge, 'now', return_value=AT + dt.timedelta(hours=1)):
                self.assertIsNone(read('snapshot')['localDiagnostic']['observedTodayTokens'])
