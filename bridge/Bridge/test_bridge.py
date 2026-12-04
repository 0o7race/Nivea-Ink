import unittest, tempfile, pathlib, json, threading, urllib.request, urllib.error, datetime as dt
from bridge import *
class BridgeTests(unittest.TestCase):
    def test_quota_by_duration(self):
        d=quota_data({'primary':{'window_minutes':10080,'used_percent':25,'resets_at':1900000000},'secondary':{'window_minutes':300,'used_percent':50}})
        self.assertEqual(d['weekly']['remainingPercent'],75); self.assertEqual(d['fiveHour']['remainingPercent'],50)
    def test_invalid_quota(self):
        self.assertIsNone(quota_data({'primary':{'window_minutes':300,'used_percent':101}}))
    def test_missing_window(self):
        self.assertIsNone(quota_data({'primary':{'window_minutes':10080,'used_percent':10}})['fiveHour']['remainingPercent'])
    def test_profile(self):
        t=now(); z=ZoneInfo('UTC'); d=t.date(); rows=[{'startDate':(d-dt.timedelta(days=i)).isoformat(),'tokens':100} for i in range(7,0,-1)]
        result={'summary':{'lifetimeTokens':1000},'dailyUsageBuckets':rows}
        p=profile_packet(result,z,t); self.assertEqual(p['data']['last7Days'],700); self.assertIsNone(p['data']['today']); self.assertEqual(p['data']['accountTotal'],1000)
        result['dailyUsageBuckets']=rows[:-1]
        with self.assertRaises(ValueError): profile_packet(result,z,t)
        result['dailyUsageBuckets']=rows+[rows[0]]
        with self.assertRaises(ValueError): profile_packet(result,z,t)
    def test_local(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp); t=now()-dt.timedelta(minutes=3)
            def event(typ,sec,**extra): return {'type':'event_msg','timestamp':iso(t+dt.timedelta(seconds=sec)),'payload':{'type':typ,**extra}}
            rows=[{'type':'session_meta','payload':{'id':'abc'}},event('token_count',0,info={'total_token_usage':{'total_tokens':100}},rate_limits={'limit_id':'codex','primary':{'window_minutes':300,'used_percent':20}}),event('token_count',1,info={'total_token_usage':{'total_tokens':100}}),event('token_count',2,info={'total_token_usage':{'total_tokens':130}}),event('agent_message',3,message='PRIVATE TEXT'),event('task_complete',4)]
            for name in ['a.jsonl','b.jsonl']: (root/name).write_text('\n'.join(map(json.dumps,rows))+'\n{partial',encoding='utf-8')
            q,f,d=scan_local(root,ZoneInfo('UTC')); self.assertEqual(q['data']['fiveHour']['remainingPercent'],80); self.assertEqual(d['observedSessionTotal'],130); self.assertEqual(sum(d['observedDailyDeltas'].values()),30); self.assertEqual(len(f['data']['messages']),2); self.assertNotIn('PRIVATE TEXT',json.dumps(f))
    def test_store(self):
        s=Store(); demo(s,ZoneInfo('UTC')); p=s.data['codex.quota']; self.assertFalse(s.put(p)); x=json.loads(json.dumps(p)); x['data']['weekly']['remainingPercent']=11
        with self.assertRaises(ValueError): s.put(x)
        x['updatedAt']=iso(now()-dt.timedelta(days=1))
        with self.assertRaises(ValueError): s.put(x)
        s.error('codex.quota','offline'); self.assertEqual(s.snapshot()['modules']['codex.quota']['status'],'cached')
    def test_http(self):
        s=Store(); s.mode='demo'; demo(s,ZoneInfo('UTC')); server=ThreadingHTTPServer(('127.0.0.1',0),handler(s,'testkey')); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); base=f'http://127.0.0.1:{server.server_port}'
        try:
            with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(base+'/api/v1/snapshot',timeout=3)
            self.assertEqual(cm.exception.code,401)
            for path in ('snapshot','codex/quota','codex/usage','codex/feed','music/current','health'):
                with urllib.request.urlopen(urllib.request.Request(base+'/api/v1/'+path,headers={'Authorization':'Bearer testkey'}),timeout=3) as r: self.assertEqual(r.status,200); json.load(r)
            for path in ('/','/simulator'):
                with urllib.request.urlopen(base+path,timeout=3) as r: self.assertEqual(r.status,200); self.assertIn(b'<!doctype html>',r.read())
        finally: server.shutdown(); server.server_close(); thread.join()
if __name__=='__main__': unittest.main(verbosity=2)
