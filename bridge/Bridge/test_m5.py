"""Local-only fixtures. The required firmware host executable parses actual Bridge HTTP bytes."""
import asyncio
import contextlib
import copy
import datetime as dt
import json
import os
from pathlib import Path
import secrets
import socket
import queue
import subprocess
import tempfile
import threading
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import bridge
import sources

@contextlib.contextmanager
def loopback(store):
    key=secrets.token_urlsafe(24)
    server=bridge.ThreadingHTTPServer(('127.0.0.1',0),bridge.handler(store,key))
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try: yield server.server_address,key
    finally: server.shutdown();server.server_close();thread.join()

def wire(address,key,path):
    with socket.create_connection(address,timeout=3) as s:
        s.sendall(('GET /api/v1/'+path+' HTTP/1.0\r\nHost: 127.0.0.1\r\nAuthorization: Bearer '+key+'\r\n\r\n').encode())
        body=bytearray()
        while chunk:=s.recv(8192):
            body.extend(chunk)
            if len(body)>70000: raise ValueError('unexpectedly large response')
        return bytes(body)

class M5Tests(unittest.TestCase):
    def test_media_states(self):
        async def none(): return None
        async def playing(): return ('playing','Track','Artist','Session')
        async def incomplete(): return ('playing','Track','','Session')
        self.assertIsNone(asyncio.run(sources.media_packet(none))['data']['track'])
        packet=asyncio.run(sources.media_packet(playing))
        self.assertEqual((packet['source'],packet['data']['track']['title']),('computer','Track'))
        with self.assertRaises(ValueError):asyncio.run(sources.media_packet(incomplete))

    def test_file_binding_and_cache(self):
        store=bridge.Store()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            args=SimpleNamespace(no_media=True,import_dir=root,calendar_source='phone',weather_provider='test-provider',weather_place='test-place')
            p=json.loads((bridge.ROOT/'protocol/examples/weather.current.json').read_bytes())
            p.update(updatedAt=bridge.iso(bridge.now()),provider='test-provider')
            p['location']['name']='test-place'
            target=root/'weather.current.json'
            target.write_text(json.dumps(p))
            (root/"weather.current.status.json").write_text(json.dumps(dict(online=True,checkedAt=bridge.iso(bridge.now()))))
            sources.collect_once(store,args)
            self.assertEqual(store.snapshot()['modules']['weather.current']['status'],'live')
            (root/"weather.current.status.json").unlink()
            sources.collect_once(store,args)
            self.assertEqual(store.snapshot()["modules"]["weather.current"]["status"],"cached")
            for invalid in [b'{' , b' '*65537,json.dumps(dict(p,provider='different')).encode()]:
                target.write_bytes(invalid)
                sources.collect_once(store,args)
                m=store.snapshot()['modules']['weather.current']
                self.assertEqual(m,dict(status='cached',snapshot=p))
            self.assertEqual(store.snapshot()['modules']['calendar.today']['status'],'no_data')

    def test_account_error_privacy(self):
        self.assertIn('missing completed daily bucket',
                      bridge.account_error(ValueError('missing completed daily bucket')))
        self.assertEqual(bridge.account_error(ValueError('untrusted detail from source')),
                         'Account read or validation failed: ValueError')

    def test_sparse_usage_contract(self):
        zone=ZoneInfo('UTC')
        at=dt.datetime(2026,11,28,23,45,tzinfo=zone)
        rows=[dict(startDate=(at.date()-dt.timedelta(days=i)).isoformat(),tokens=2)
              for i in range(7,0,-1)]
        profile=dict(summary=dict(lifetimeTokens=1000),dailyUsageBuckets=rows)
        # Explicit sparse compatibility must also accept an ordinary complete week.
        self.assertIsNone(bridge.profile_packet(profile,zone,at,True)['data']['today'])
        del rows[3]
        profile['summary']['lifetimeTokens']=sum(r['tokens'] for r in rows)
        with self.assertRaisesRegex(ValueError,'missing completed'):
            bridge.profile_packet(profile,zone,at)
        data=bridge.profile_packet(profile,zone,at,True)['data']
        self.assertEqual(data['dailyLast7Days'][3]['tokens'],0)
        self.assertIsNone(data['today'])
        rows.append(dict(startDate=at.date().isoformat(),tokens=0))
        self.assertEqual(bridge.profile_packet(profile,zone,at,True)['data']['today'],0)
        profile['summary']['lifetimeTokens']+=1
        with self.assertRaisesRegex(ValueError,'preconditions'):
            bridge.profile_packet(profile,zone,at,True)
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError,'duplicate'):
            bridge.profile_packet(profile,zone,at,True)
        with self.assertRaisesRegex(ValueError,'invalid profile'):
            bridge.profile_packet(None,zone,at,True)

    def test_usage_expires_on_statistics_midnight(self):
        store=bridge.Store();zone=ZoneInfo('UTC')
        at=dt.datetime(2026,11,28,23,59,tzinfo=zone)
        rows=[dict(startDate=(at.date()-dt.timedelta(days=i)).isoformat(),tokens=0)
              for i in range(7,0,-1)]
        store.put(bridge.profile_packet(dict(summary=dict(lifetimeTokens=0),dailyUsageBuckets=rows),zone,at))
        with patch.object(bridge,'now',return_value=at+dt.timedelta(minutes=1)):
            self.assertEqual(store.snapshot()['modules']['codex.usage']['status'],'stale')

    def test_cli_local_binding_and_secret_output(self):
        key=secrets.token_urlsafe(24)
        env=dict(os.environ,NIVEA_BRIDGE_PAIRING_KEY=key)
        proc=subprocess.Popen([sys.executable,'-u',str(bridge.ROOT/'bridge.py'),'--demo','--port','0'],
                              env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            # Only keep the known startup descriptor in memory. Never include the key
            # or captured output as an assertion message.
            startup=queue.Queue(maxsize=1)
            threading.Thread(target=lambda: startup.put(proc.stdout.readline()),daemon=True).start()
            line=startup.get(timeout=8)
            self.assertTrue(b'http://127.0.0.1:' in line)
            port=int(line.split(b'http://127.0.0.1:')[1].split(b'/')[0])
            self.assertIn(b'200',wire(('127.0.0.1',port),key,'health').splitlines()[0])
        finally:
            proc.terminate()
            out,err=proc.communicate(timeout=5)
        self.assertFalse(key.encode() in line+out+err)
        denied=subprocess.run([sys.executable,str(bridge.ROOT/'bridge.py'),'--lan','--demo'],
                              env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=5)
        self.assertNotEqual(denied.returncode,0)
        self.assertFalse(key.encode() in denied.stdout+denied.stderr)

    def test_deadline(self):
        store=bridge.Store()
        bridge.demo(store,ZoneInfo('UTC'))
        p=store.data['codex.quota'];at=bridge.stamp(p['updatedAt'])
        with patch.object(bridge,'now',return_value=at+dt.timedelta(minutes=10)):
            self.assertEqual(store.snapshot()['modules']['codex.quota']['status'],'stale')

    def test_wire_to_firmware(self):
        self.assertTrue(Path(os.environ.get("NIVEA_RECEIVER_TEST_EXE","")).is_file(),"Build receiver.cmd and set NIVEA_RECEIVER_TEST_EXE before the suite")
        store=bridge.Store()
        # Unit-test fixtures are never written to the user's Bridge or a real device.
        bridge.demo(store,ZoneInfo('UTC'))
        phone=copy.deepcopy(store.data['music.current']);phone['source']='phone';store.put(phone)
        weather=json.loads((bridge.ROOT/'protocol/examples/weather.current.json').read_bytes())
        weather['provider']='test-provider';weather['location']['name']='test-place';store.put(weather)
        calendar=json.loads((bridge.ROOT/'protocol/examples/calendar.empty.json').read_bytes());store.put(calendar)
        with loopback(store) as (address,key):
            paths=['codex/quota','codex/usage','codex/feed','music/current','music/phone','weather/current','calendar/today']
            for i,path in enumerate(paths):
                with self.subTest(path=path):
                    r=subprocess.run([os.environ['NIVEA_RECEIVER_TEST_EXE'],'--http',str(i)],input=wire(address,key,path),capture_output=True)
                    self.assertEqual(r.returncode,0,r.stdout)
            exe=os.environ['NIVEA_RECEIVER_TEST_EXE']
            health=subprocess.run([exe,'--http','health'],input=wire(address,key,'health'),capture_output=True)
            self.assertEqual(health.returncode,0,health.stdout)
            with store.lock: store.data.pop('codex.usage')
            self.assertIn(b'503',wire(address,key,'codex/usage').splitlines()[0])
            for slot in (0,2,3):
                r=subprocess.run([exe,'--http',str(slot)],input=wire(address,key,paths[slot]),capture_output=True)
                self.assertEqual(r.returncode,0,r.stdout)
            self.assertIn(b'401',wire(address,'invalid','codex/feed').splitlines()[0])
            store.mode='demo'
            r=subprocess.run([os.environ['NIVEA_RECEIVER_TEST_EXE'],'--http','0'],input=wire(address,key,paths[0]),capture_output=True)
            self.assertNotEqual(r.returncode,0)

