import datetime as dt
import http.client
import json
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import bridge
from test_m5 import loopback


class UsageTodayTests(unittest.TestCase):
    def setUp(self):
        self.clock = dt.datetime(2026, 12, 4, 11, tzinfo=bridge.UTC)
        self.store = bridge.Store()
        now = patch.object(bridge, 'now', side_effect=lambda: self.clock)
        now.start()
        self.addCleanup(now.stop)

    def account_usage(self, today, zone='UTC'):
        tz = ZoneInfo(zone)
        day = self.clock.astimezone(tz).date()
        rows = [{'startDate': (day - dt.timedelta(days=i)).isoformat(), 'tokens': i}
                for i in range(7, 0, -1)]
        if today is not None:
            rows.append({'startDate': day.isoformat(), 'tokens': today})
        snapshot = bridge.profile_packet({'summary': {'lifetimeTokens': 300}, 'dailyUsageBuckets': rows},
                                         tz, self.clock)
        self.store.put(snapshot)
        return snapshot

    def local(self, **overrides):
        self.store.diagnostic = dict(observedTodayTokens=45, observedTodayScope=bridge.LOCAL_USAGE_SCOPE,
                                     observedTodayDate=self.clock.date().isoformat(),
                                     observedTodayUpdatedAt=bridge.iso(self.clock), truncated=True)
        self.store.diagnostic.update(overrides)

    def choice(self):
        return self.store.snapshot(usage_today_display=True)['usageTodayDisplay']

    def test_account_positive_and_explicit_zero_win_even_if_cached(self):
        self.local()
        for value in (25, 0):
            with self.subTest(value=value):
                self.clock += dt.timedelta(seconds=1)
                packet = self.account_usage(value)
                self.store.error('codex.usage', 'WHAM request failed')
                self.assertEqual(self.choice(), dict(tokens=value, source='account', date='2026-12-04', timezone='UTC'))
                self.assertEqual(self.store.data['codex.usage'], packet)

    def test_valid_same_day_local_observation_supplies_null_or_absent_account(self):
        self.local()
        self.assertEqual(self.choice(), dict(tokens=45, source='local', date='2026-12-04', timezone='UTC'))
        packet = self.account_usage(None)
        self.assertEqual(self.choice()['source'], 'local')
        self.assertIsNone(packet['data']['today'])

    def test_missing_or_invalid_local_observation_keeps_empty_display(self):
        self.account_usage(None)
        self.assertIsNone(self.choice()['tokens'])
        for invalid in (
                dict(observedTodayTokens=None), dict(observedTodayTokens=True), dict(observedTodayTokens=-1),
                dict(observedTodayTokens=9007199254740992), dict(observedTodayScope='other'),
                dict(observedTodayDate='2026-12-03'),
                dict(observedTodayUpdatedAt='2026-12-03T23:59:59Z'),
                dict(observedTodayUpdatedAt='2026-12-04T11:00:00'),
                dict(observedTodayUpdatedAt='bad timestamp'),
                dict(observedTodayUpdatedAt='2026-12-04T11:00:01Z')):
            with self.subTest(invalid=invalid):
                self.local(**invalid)
                self.assertEqual((self.choice()['tokens'], self.choice()['source']), (None, None))

    def test_local_observation_expires_on_the_same_utc_day(self):
        self.local(observedTodayUpdatedAt=bridge.iso(self.clock - dt.timedelta(seconds=1799)))
        self.assertEqual(self.choice()['tokens'], 45)
        self.clock += dt.timedelta(seconds=1)
        self.assertIsNone(self.choice()['tokens'])
        self.assertEqual(self.store.diagnostic['observedTodayTokens'], 45)

    def test_source_switches_in_both_directions_without_changing_history(self):
        self.local()
        self.account_usage(None)
        self.assertEqual(self.choice()['source'], 'local')
        self.clock += dt.timedelta(seconds=1)
        account = self.account_usage(9)
        self.assertEqual((self.choice()['source'], self.choice()['tokens']), ('account', 9))
        expected_history = {k: account['data'][k] for k in ('last7Days', 'accountTotal', 'dailyLast7Days')}
        self.clock += dt.timedelta(seconds=1)
        returned_to_local = self.account_usage(None)
        self.assertEqual((self.choice()['source'], self.choice()['tokens']), ('local', 45))
        self.assertEqual({k: returned_to_local['data'][k] for k in expected_history}, expected_history)

    def test_beijing_0800_starts_new_display_day(self):
        self.clock = dt.datetime(2026, 12, 4, 7, 59, 59, tzinfo=ZoneInfo('Asia/Shanghai')).astimezone(bridge.UTC)
        self.account_usage(23)
        self.local()
        self.assertEqual((self.choice()['date'], self.choice()['source']), ('2026-12-03', 'account'))
        self.clock += dt.timedelta(seconds=1)
        self.assertEqual(self.choice(), dict(tokens=None, source=None, date='2026-12-04', timezone='UTC'))
        self.local()
        self.assertEqual(self.choice()['source'], 'local')

    def test_foreign_account_statistics_day_is_not_relabelled_utc(self):
        self.account_usage(16, zone='Asia/Shanghai')
        self.assertIsNone(self.choice()['tokens'])

    def test_opt_in_is_bearer_protected_and_v1_account_payload_is_unchanged(self):
        original = self.account_usage(None)
        self.local()
        with loopback(self.store) as (address, key):
            def request(path, negotiate=False, authorize=True):
                headers = {'Authorization': 'Bearer ' + key} if authorize else {}
                if negotiate:
                    headers['X-Nivea-Usage-Today'] = 'display-v1'
                conn = http.client.HTTPConnection(*address, timeout=3)
                try:
                    conn.request('GET', '/api/v1/' + path, headers=headers)
                    response = conn.getresponse()
                    return response.status, json.load(response)
                finally:
                    conn.close()

            self.assertEqual(request('snapshot', negotiate=True, authorize=False)[0], 401)
            _, legacy = request('snapshot')
            _, modern = request('snapshot', negotiate=True)
            self.assertNotIn('usageTodayDisplay', legacy)
            self.assertEqual(modern.pop('usageTodayDisplay')['source'], 'local')
            self.assertEqual(legacy, modern)
            self.assertEqual(request('codex/usage'), (200, original))
            self.assertEqual(request('codex/usage', negotiate=True), (200, original))
