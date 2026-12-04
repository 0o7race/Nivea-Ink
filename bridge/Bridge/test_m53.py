import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import bridge


class ServiceTests(unittest.TestCase):
    zone = ZoneInfo('UTC')

    def test_history_and_observation_have_independent_clocks(self):
        old = bridge.now() - dt.timedelta(days=7)
        event = dict(type='event_msg', timestamp=bridge.iso(old), payload={'type':'task_complete'})
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'local.jsonl'
            path.write_text(json.dumps(event)+'\n')
            _, feed, _ = bridge.scan_local(Path(tmp), self.zone)
            self.assertEqual(feed['data']['messages'][0]['occurredAt'], bridge.iso(old))
            store = bridge.Store()
            store.put(feed)
            self.assertEqual(store.snapshot()['modules']['codex.feed']['status'], 'live')
            with patch.object(bridge,'now',return_value=bridge.stamp(feed['updatedAt'])+dt.timedelta(seconds=900)):
                self.assertEqual(store.snapshot()['modules']['codex.feed']['status'],'stale')
            path.write_text(path.read_text()+'{broken}\n')
            self.assertIsNone(bridge.scan_local(Path(tmp),self.zone)[1])

    def test_quota_scope_and_unchanged_historical_watermark(self):
        old = bridge.now() - dt.timedelta(hours=1)
        win = {'primary':{'windowDurationMins':300,'usedPercent':20}}
        with patch.object(bridge,'rpc_call',return_value={'rateLimitsByLimitId':{'codex':win}}):
            real = bridge.current_quota('fixture')
        s = bridge.Store()
        historical = dict(real, updatedAt=bridge.iso(old))
        s.put(historical)
        self.assertEqual(s.snapshot()['modules']['codex.quota']['status'],'stale')
        s.put(real)
        self.assertEqual(s.snapshot()['modules']['codex.quota']['status'],'live')
        with patch.object(bridge,'rpc_call',return_value={'rateLimits':dict(win,limitId='unrelated')}):
            with self.assertRaises(ValueError):
                bridge.current_quota('fixture')

    def test_account_switch_discards_other_identity(self):
        store = bridge.Store()
        bridge.demo(store,self.zone)
        store.scope = b'previous'
        args = SimpleNamespace(account=True,codex_exe='fixture',codex_home=Path('.'),assume_missing_zero=True)
        with patch.object(bridge,'scan_local',return_value=(None,None,{})), \
             patch.object(bridge,'account_scope',return_value=b'current'), \
             patch.object(bridge,'current_quota',side_effect=TimeoutError), \
             patch.object(bridge,'rpc_profile',side_effect=TimeoutError):
            bridge.collect_once(store,args,self.zone)
        for kind in ('codex.quota','codex.usage'):
            self.assertEqual(store.snapshot()['modules'][kind]['status'],'no_data')

    def test_midnight_partial_day_is_not_yesterday(self):
        end = dt.datetime(2027,1,1,0,0,tzinfo=self.zone)
        rows=[dict(startDate=(end.date()-dt.timedelta(days=i)).isoformat(),tokens=i) for i in range(1,8)]
        data=dict(dailyUsageBuckets=rows,summary={'lifetimeTokens':28})
        p=bridge.profile_packet(data,self.zone,end)['data']
        self.assertEqual((p['yesterday'],p['today'],p['last7Days']), (1,None,28))
        rows.append(dict(startDate='2027-01-01',tokens=0))
        self.assertEqual(bridge.profile_packet(data,self.zone,end)['data']['today'],0)
        rows.pop(1)
        with self.assertRaisesRegex(ValueError,'sparse zero preconditions'):
            bridge.profile_packet(data,self.zone,end,True)

