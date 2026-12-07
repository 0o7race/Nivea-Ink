import base64
import copy
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import urllib.error
from zoneinfo import ZoneInfo

import bridge
import usage_evidence as evidence


class UsageEvidenceTests(unittest.TestCase):
    zone = ZoneInfo('UTC')
    at = dt.datetime(2026, 12, 10, 12, tzinfo=zone)

    def setUp(self):
        self.profile = {'summary': {'lifetimeTokens': 10}, 'dailyUsageBuckets': []}
        self.wham = {'stats': {'lifetime_tokens': 10, 'daily_usage_buckets': [],
                               'cumulative_daily_usage_buckets': []},
                     'metadata': {'stats_as_of': '2026-12-10', 'stats_error': None,
                                  'generated_at': '2026-12-10T11:59:00Z'}}
        for i in range(1, 11):
            day = f'2026-12-{i:02}'
            self.profile['dailyUsageBuckets'].append({'startDate': day, 'tokens': 1})
            self.wham['stats']['daily_usage_buckets'].append({'start_date': day, 'tokens': 1})
            self.wham['stats']['cumulative_daily_usage_buckets'].append({'start_date': day, 'tokens': i})

    def omit(self, *days):
        for rows, key in [(self.profile['dailyUsageBuckets'], 'startDate'),
                          (self.wham['stats']['daily_usage_buckets'], 'start_date'),
                          (self.wham['stats']['cumulative_daily_usage_buckets'], 'start_date')]:
            rows[:] = [r for r in rows if int(r[key][-2:]) not in days]

    def collect(self, confirmed=None):
        confirmed = self.profile if confirmed is None else confirmed
        with patch.object(bridge, 'now', return_value=self.at), \
             patch.object(bridge, 'rpc_profile', return_value=self.profile), \
             patch.object(bridge, 'rpc_sequence', return_value=(confirmed, {})), \
             patch.object(evidence, 'fetch_profile', return_value=self.wham) as fetch:
            return bridge.account_usage('fixture', self.zone), fetch.call_count

    def poll_usage(self, store, final_scope=b'fixture', assume_missing_zero=False):
        args = SimpleNamespace(account=True, codex_home=Path('.'), codex_exe='fixture',
                               assume_missing_zero=assume_missing_zero)
        quota = bridge.packet('codex.quota', bridge.quota_data({
            'primary': {'window_minutes': 300, 'used_percent': 3}}), self.at)
        with patch.object(bridge, 'now', return_value=self.at), \
             patch.object(bridge, 'scan_local', return_value=(None, None, {})), \
             patch.object(bridge, 'account_scope', side_effect=[b'fixture', b'fixture', final_scope]), \
             patch.object(bridge, 'current_quota', return_value=quota), \
             patch.object(bridge, 'rpc_profile', return_value=self.profile), \
             patch.object(bridge, 'rpc_sequence', return_value=(self.profile, {})), \
             patch.object(evidence, 'fetch_profile', return_value=self.wham) as fetch:
            bridge.collect_once(store, args, self.zone)
        return fetch.call_count

    def test_sparse_zero_fills_completed_days_and_preserves_today(self):
        for days in ((9,), (7, 8, 9)):
            for today in (None, 0, 2):
                with self.subTest(days=days, today=today):
                    self.profile = {'summary': {'lifetimeTokens': 9 - len(days) + (today or 0)},
                                    'dailyUsageBuckets': [
                                        {'startDate': f'2026-12-{i:02}', 'tokens': 1}
                                        for i in range(1, 10) if i not in days]}
                    if today is not None:
                        self.profile['dailyUsageBuckets'].append(
                            {'startDate': '2026-12-10', 'tokens': today})
                    store = bridge.Store()
                    self.assertEqual(self.poll_usage(store, assume_missing_zero=True), 0)
                    data = store.data['codex.usage']['data']
                    self.assertEqual(data['yesterday'], 0)
                    self.assertEqual(data['today'], today)
                    self.assertEqual(data['last7Days'], 7 - len(days))
                    self.assertEqual([row['tokens'] for row in data['dailyLast7Days']],
                                     [int(i not in days) for i in range(3, 10)])

    def test_sparse_zero_falls_back_to_wham_for_unexplained_positive_usage(self):
        self.omit(8, 9)
        store = bridge.Store()
        self.assertEqual(self.poll_usage(store, assume_missing_zero=True), 1)
        self.assertNotIn('codex.usage', store.data)
        self.assertIn('WHAM insufficient cumulative evidence', store.errors['codex.usage'])

    def test_sparse_zero_falls_back_to_wham_for_unique_positive_bucket(self):
        self.omit(9)
        store = bridge.Store()
        self.assertEqual(self.poll_usage(store, assume_missing_zero=True), 1)
        self.assertEqual(store.data['codex.usage']['data']['yesterday'], 1)

    def test_strict_collection_requires_wham_even_if_visible_buckets_equal_lifetime(self):
        self.omit(9)
        self.profile['summary']['lifetimeTokens'] = 9
        store = bridge.Store()
        self.assertEqual(self.poll_usage(store), 1)
        self.assertNotIn('codex.usage', store.data)

    def test_complete_uses_only_rpc(self):
        packet, calls = self.collect()
        self.assertEqual(calls, 0)
        self.assertEqual(packet['data']['last7Days'], 7)

    def test_complete_today_keeps_null_zero_and_positive_distinct(self):
        today = self.profile['dailyUsageBuckets'].pop()
        for value in (None, 0, 2):
            with self.subTest(value=value):
                self.profile['summary']['lifetimeTokens'] = 9 + (value or 0)
                if value is not None:
                    self.profile['dailyUsageBuckets'].append(dict(today, tokens=value))
                packet, calls = self.collect()
                self.assertEqual(calls, 0)
                self.assertEqual(packet['data']['today'], value)
                self.assertEqual(packet['data']['last7Days'], 7)
                if value is not None:
                    self.profile['dailyUsageBuckets'].pop()

    def test_reread_accepts_equivalent_daily_rows_in_a_different_order(self):
        self.omit(5)
        confirmed = copy.deepcopy(self.profile)
        confirmed['dailyUsageBuckets'].reverse()
        packet, calls = self.collect(confirmed)
        self.assertEqual(calls, 1)
        self.assertEqual(packet['data']['dailyLast7Days'][2]['tokens'], 1)

    def test_reread_rejects_changed_or_invalid_buckets_before_wham(self):
        self.omit(5)
        changes = ({'tokens': 2}, {'tokens': True}, {'startDate': '2026-12-02'},
                   {'startDate': '2026-12-11'}, {'endDate': '2026-12-03'})
        for change in changes:
            with self.subTest(change=change):
                confirmed = copy.deepcopy(self.profile)
                confirmed['dailyUsageBuckets'][0].update(change)
                confirmed['dailyUsageBuckets'].reverse()
                with patch.object(bridge, 'now', return_value=self.at), \
                     patch.object(bridge, 'rpc_profile', return_value=self.profile), \
                     patch.object(bridge, 'rpc_sequence', return_value=(confirmed, {})), \
                     patch.object(evidence, 'fetch_profile') as fetch:
                    with self.assertRaisesRegex(evidence.EvidenceError, 'snapshot mismatch'):
                        bridge.account_usage('fixture', self.zone)
                    fetch.assert_not_called()

    def test_same_content_older_wham_confirmation_keeps_packet_and_clears_error(self):
        store = bridge.Store()
        self.poll_usage(store)
        original = store.data['codex.usage']
        store.error('codex.usage', 'WHAM request failed')
        self.omit(5)
        self.at += dt.timedelta(minutes=2)
        self.poll_usage(store)
        self.assertIs(store.data['codex.usage'], original)
        self.assertNotIn('codex.usage', store.errors)
        self.assertEqual(store.usage_validated_at, self.at)
        with patch.object(bridge, 'now', return_value=self.at):
            self.assertEqual(store.snapshot()['modules']['codex.usage']['status'], 'live')

    def test_older_equal_confirmation_does_not_extend_packet_freshness(self):
        store = bridge.Store()
        self.poll_usage(store)
        original = store.data['codex.usage']
        self.omit(5)
        self.at += dt.timedelta(minutes=31)
        self.poll_usage(store)
        self.assertIs(store.data['codex.usage'], original)
        self.assertEqual(store.usage_validated_at, self.at)
        self.assertNotIn('codex.usage', store.errors)
        with patch.object(bridge, 'now', return_value=self.at):
            self.assertEqual(store.snapshot()['modules']['codex.usage']['status'], 'stale')

    def test_older_different_wham_confirmation_is_rejected(self):
        store = bridge.Store()
        self.poll_usage(store)
        original = store.data['codex.usage']
        original_time = self.at
        self.omit(5)
        self.at += dt.timedelta(minutes=2)
        self.profile['summary']['lifetimeTokens'] += 1
        self.profile['dailyUsageBuckets'][-1]['tokens'] += 1
        stats = self.wham['stats']
        stats['lifetime_tokens'] += 1
        stats['daily_usage_buckets'][-1]['tokens'] += 1
        stats['cumulative_daily_usage_buckets'][-1]['tokens'] += 1
        proof, _ = self.collect()
        self.assertNotEqual(proof['data'], original['data'])
        self.poll_usage(store)
        self.assertIs(store.data['codex.usage'], original)
        self.assertEqual(store.usage_validated_at, original_time)
        self.assertIn('old/conflicting snapshot', store.errors['codex.usage'])

    def test_older_equal_direct_rpc_is_not_wham_confirmation(self):
        store = bridge.Store()
        self.poll_usage(store)
        original = store.data['codex.usage']
        original_time = self.at
        self.at -= dt.timedelta(minutes=1)
        self.poll_usage(store)
        self.assertIs(store.data['codex.usage'], original)
        self.assertEqual(store.usage_validated_at, original_time)
        self.assertIn('old/conflicting snapshot', store.errors['codex.usage'])

    def test_previous_day_wham_packet_cannot_confirm_the_current_day(self):
        store = bridge.Store()
        self.poll_usage(store)
        original = store.data['codex.usage']
        original_time = self.at
        self.omit(5)
        older, _ = self.collect()
        self.assertEqual(older['data'], original['data'])
        self.at += dt.timedelta(days=1)
        with patch.object(bridge, 'now', return_value=self.at):
            with self.assertRaisesRegex(ValueError, 'crossed statistics day'):
                store.put(older, usage_scope=b'fixture', wham_confirmed=True)
        self.assertIs(store.data['codex.usage'], original)
        self.assertEqual(store.usage_validated_at, original_time)

    def test_account_change_during_wham_read_discards_old_account(self):
        store = bridge.Store()
        self.poll_usage(store)
        self.omit(5)
        self.at += dt.timedelta(minutes=2)
        self.poll_usage(store, final_scope=b'other-account')
        self.assertEqual(store.scope, b'other-account')
        self.assertNotIn('codex.usage', store.data)
        self.assertIsNone(store.usage_validated_at)
        self.assertIn('account changed during read', store.errors['codex.usage'])

    def test_isolated_positive_residual_and_missing_today(self):
        self.omit(5)
        self.profile['dailyUsageBuckets'].pop()
        self.wham['stats']['daily_usage_buckets'].pop()
        # Keep today's cumulative anchor; its positive increment is consistent
        # with one absent bucket, but today's partial day must stay null.
        packet, calls = self.collect()
        self.assertEqual(calls, 1)
        self.assertEqual(packet['data']['dailyLast7Days'][2]['tokens'], 1)
        self.assertIsNone(packet['data']['today'])
        self.assertEqual(packet['updatedAt'], '2026-12-10T11:59:00.000+00:00')

    def test_adjacent_positive_residual_ambiguous(self):
        self.omit(4, 5)
        with self.assertRaisesRegex(evidence.EvidenceError, 'insufficient'):
            self.collect()

    def test_adjacent_zero_residual_unique(self):
        self.omit(4, 5)
        for row in self.wham['stats']['cumulative_daily_usage_buckets']:
            if row['start_date'] > '2026-12-05':
                row['tokens'] -= 2
        self.profile['summary']['lifetimeTokens'] = self.wham['stats']['lifetime_tokens'] = 8
        packet, _ = self.collect()
        self.assertEqual([v['tokens'] for v in packet['data']['dailyLast7Days']], [1,0,0,1,1,1,1])

    def test_unbracketed_day_stays_unknown(self):
        self.omit(3)
        del self.wham['stats']['cumulative_daily_usage_buckets'][:2]
        with self.assertRaisesRegex(evidence.EvidenceError, 'insufficient'):
            self.collect()

    def test_yesterday_cutoff_generated_today_keeps_today_unknown(self):
        self.omit(5, 10)
        self.profile['summary']['lifetimeTokens'] = self.wham['stats']['lifetime_tokens'] = 9
        self.wham['metadata']['stats_as_of'] = '2026-12-09'
        packet, calls = self.collect()
        self.assertEqual(calls, 1)
        self.assertIsNone(packet['data']['today'])
        self.assertEqual((packet['data']['yesterday'], packet['data']['last7Days']), (1, 7))

    def test_snapshot_and_integrity_failures(self):
        self.omit(5)
        for target, key, value in [
                (self.wham['stats'], 'lifetime_tokens', 11),
                (self.wham['stats']['daily_usage_buckets'][0], 'tokens', 2),
                (self.wham['stats']['daily_usage_buckets'][0], 'tokens', True),
                (self.wham['stats']['cumulative_daily_usage_buckets'][5], 'tokens', 1),
                (self.wham['stats']['cumulative_daily_usage_buckets'][2], 'start_date', '2026-12-02'),
                (self.wham['metadata'], 'stats_as_of', '2026-12-08'),
                (self.wham['metadata'], 'stats_as_of', '2026-12-09'),  # has later rows
                (self.wham['metadata'], 'generated_at', '2026-12-10T13:30:00Z'),
                (self.wham['metadata'], 'stats_error', 'private upstream error')]:
            with self.subTest(key=key), patch.dict(target, {key:value}), self.assertRaises(evidence.EvidenceError):
                self.collect()

    def test_changed_rpc_snapshot_does_not_fetch(self):
        self.omit(5)
        changed = copy.deepcopy(self.profile)
        changed['summary']['lifetimeTokens'] += 1
        with patch.object(bridge, 'now', return_value=self.at), \
             patch.object(bridge, 'rpc_profile', return_value=self.profile), \
             patch.object(bridge, 'rpc_sequence', return_value=(changed,{})), \
             patch.object(evidence, 'fetch_profile') as fetch, self.assertRaisesRegex(evidence.EvidenceError,'mismatch'):
            bridge.account_usage('fixture',self.zone)
        fetch.assert_not_called()

    def test_http_failure_is_sanitized_and_redirects_refused(self):
        claims = {'https://api.openai.com/auth':{'chatgpt_account_id':'fixture'}}
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
        auth = {'authToken':'x.'+payload+'.x','authMethod':'chatgpt'}
        opener = Mock()
        for error in [TimeoutError('private'), urllib.error.HTTPError('private',401,'private',{},None)]:
            opener.open.side_effect = error
            with patch('urllib.request.build_opener',return_value=opener), self.assertRaises(evidence.EvidenceError) as err:
                evidence.fetch_profile(auth)
            self.assertEqual(str(err.exception),'WHAM request failed')
        self.assertIsNone(evidence.NoRedirect().redirect_request(None))

    def test_wham_outage_retains_cache_and_other_modules(self):
        self.omit(5)
        packet,_ = self.collect()
        store=bridge.Store()
        store.scope=b'fixture'
        with patch.object(bridge,'now',return_value=self.at):
            store.put(packet)
        bridge_args=SimpleNamespace(account=True,codex_home=Path('.'),codex_exe='fixture',assume_missing_zero=False)
        quota=bridge.packet('codex.quota',bridge.quota_data({'primary':{'window_minutes':300,'used_percent':3}}),self.at)
        with patch.object(bridge,'now',return_value=self.at), patch.object(bridge,'scan_local',return_value=(None,None,{})), \
             patch.object(bridge,'account_scope',return_value=b'fixture'), patch.object(bridge,'current_quota',return_value=quota), \
             patch.object(bridge,'rpc_profile',return_value=self.profile), patch.object(bridge,'rpc_sequence',return_value=(self.profile,{})), \
             patch.object(evidence,'fetch_profile',side_effect=evidence.EvidenceError('WHAM request failed')):
            bridge.collect_once(store,bridge_args,self.zone)
        self.assertEqual(store.data['codex.usage'],packet)
        self.assertEqual(store.errors['codex.usage'],'WHAM request failed')
        self.assertIn('codex.quota',store.data)
