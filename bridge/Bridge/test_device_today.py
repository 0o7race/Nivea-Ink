import datetime as dt
import http.client
import json
import os
import subprocess
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import bridge
from test_m5 import loopback


class DeviceTodayTests(unittest.TestCase):
    def setUp(self):
        self.clock = dt.datetime(2026, 12, 4, 11, tzinfo=bridge.UTC)
        clock = patch.object(bridge, 'now', side_effect=lambda: self.clock)
        clock.start()
        self.addCleanup(clock.stop)
        self.store = bridge.Store()
        self.local()

    def local(self, age=0):
        self.store.diagnostic = dict(observedTodayTokens=45,
                                     observedTodayScope=bridge.LOCAL_USAGE_SCOPE,
                                     observedTodayDate=self.clock.date().isoformat(),
                                     observedTodayUpdatedAt=bridge.iso(self.clock - dt.timedelta(seconds=age)))

    def request(self, address, key, path='codex/usage-today'):
        conn = http.client.HTTPConnection(*address, timeout=3)
        try:
            conn.request('GET', '/api/v1/' + path, headers={'Authorization': 'Bearer ' + key})
            response = conn.getresponse()
            body = response.read()
            return response.status, response.getheader('X-Nivea-Status'), body
        finally:
            conn.close()

    def account(self, today):
        rows = [{'startDate': (self.clock.date() - dt.timedelta(days=i)).isoformat(), 'tokens': i}
                for i in range(7, 0, -1)]
        if today is not None:
            rows.append({'startDate': self.clock.date().isoformat(), 'tokens': today})
        packet = bridge.profile_packet({'summary': {'lifetimeTokens': 300}, 'dailyUsageBuckets': rows},
                                       ZoneInfo('UTC'), self.clock)
        self.store.put(packet)
        return packet

    def test_bearer_and_independent_observation(self):
        old = self.account(0)
        with loopback(self.store) as (address, key):
            self.assertEqual(self.request(address, 'wrong-key')[0], 401)
            code, state, body = self.request(address, key)
            self.assertEqual((code, state), (200, 'live'))
            self.assertEqual(json.loads(body), dict(tokens=45, source='local', date='2026-12-04',
                                                   timezone='UTC', observedAt=bridge.iso(self.clock)))
            self.assertEqual(json.loads(self.request(address, key, 'codex/usage')[2]), old)
            self.assertNotIn('usageTodayDisplay', json.loads(self.request(address, key, 'snapshot')[2]))
            self.store.mode = 'demo'
            self.assertEqual(self.request(address, key)[0], 204)

    def test_missing_expired_and_utc_midnight(self):
        with loopback(self.store) as (address, key):
            self.local(age=1799)
            self.assertEqual(self.request(address, key)[0], 200)
            self.clock += dt.timedelta(seconds=1)
            self.assertEqual(self.request(address, key)[0], 204)
            self.store.diagnostic = {}
            self.assertEqual(self.request(address, key)[0], 204)
            self.clock = self.clock.replace(hour=23, minute=59, second=59)
            self.local()
            self.assertEqual(self.request(address, key)[0], 200)
            self.clock += dt.timedelta(seconds=1)
            self.assertEqual(self.request(address, key)[0], 204)

    @unittest.skipUnless(os.environ.get('NIVEA_USAGE_TODAY_HOST'), 'requires the compiled H716 host test')
    def test_h716_projection_over_bearer_loopback(self):
        exe = os.environ['NIVEA_USAGE_TODAY_HOST']
        wire = []
        with loopback(self.store) as (address, key):
            for today, expected, render in ((None, -1, 45), (0, 0, -1), (12, 12, -1), (None, -1, 45)):
                self.clock += dt.timedelta(seconds=1)
                packet = self.account(today)
                code, _, account = self.request(address, key, 'codex/usage')
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(account), packet)
                code, _, local = self.request(address, key)
                self.assertEqual(code, 200)
                wire.extend([bridge.iso(self.clock), account.decode(), local.decode(), f'{expected} {render}'])
            self.clock += dt.timedelta(minutes=30)
            self.assertEqual(self.request(address, key)[0], 204)
            wire.extend([bridge.iso(self.clock), account.decode(), '', '-1 -1'])
        result = subprocess.run([exe, '--wire'], input='\n'.join(wire) + '\n', text=True,
                                capture_output=True, timeout=12)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('5 wire cases PASS', result.stdout)
