"""Opt-in real-source check. Prints availability only, never writes a snapshot."""
import argparse
import asyncio
import os
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo
import bridge
import sources
from test_m5 import loopback,wire

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--receiver',required=True)
    parser.add_argument('--codex-exe',required=True)
    parser.add_argument('--timezone',default='UTC')
    parser.add_argument('--assume-missing-zero', action='store_true')
    parser.add_argument('--require-usage', action='store_true',
                        help='Fail if the real account Usage packet is unavailable')
    args=parser.parse_args()
    zone=ZoneInfo(args.timezone);store=bridge.Store()
    session_root=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'sessions'
    from types import SimpleNamespace
    config = SimpleNamespace(codex_home=session_root.parent, account=True, codex_exe=args.codex_exe,
                             assume_missing_zero=args.assume_missing_zero)
    bridge.collect_once(store, config, zone)
    for kind in ('codex.quota', 'codex.feed', 'codex.usage'):
        module = store.snapshot()['modules'][kind]
        print(kind, 'quality:', module['status'], 'diagnosis:', store.errors.get(kind, 'valid'))
    usage = store.data.get('codex.usage')
    if args.require_usage and (not usage or 'codex.usage' in store.errors):
        raise SystemExit('FAIL: required real account Usage unavailable')
    if usage:
        print('Usage today available:', usage['data']['today'] is not None)
    feed = store.data.get('codex.feed')
    if feed:
        print('Event times retained:', all(bridge.stamp(x['occurredAt']) <= bridge.stamp(feed['updatedAt'])
                                          for x in feed['data']['messages']))
    try:
        p=asyncio.run(sources.media_packet());store.put(p);print('GSMTC state:',p['data']['playbackState'])
    except Exception as exc:print('GSMTC unavailable:',type(exc).__name__)
    with loopback(store) as (address,key):
        proc=subprocess.run([args.receiver,'--http','health'],input=wire(address,key,'health'),capture_output=True)
        if proc.returncode or b'401' not in wire(address,'invalid','health').splitlines()[0]:
            raise SystemExit('FAIL: health or authorization')
        print('PASS: authenticated health and rejection of invalid credentials')
        for route in ('music/phone','weather/current','calendar/today'):
            if b'503' not in wire(address,key,route).splitlines()[0]:
                raise SystemExit('FAIL: unconfigured module response')
            print(route,'PASS: no_data')
        for slot,kind in enumerate(('codex.quota','codex.usage','codex.feed','music.current')):
            if kind not in store.data:
                print(kind,'BLOCKED: source unavailable')
                continue
            proc=subprocess.run([args.receiver,'--live-http',str(slot)],input=wire(address,key,kind.replace('.','/')),capture_output=True)
            print(kind,'Bridge -> firmware host receiver:', 'PASS' if proc.returncode==0 else 'FAIL')
            if proc.returncode:raise SystemExit(1)
if __name__=='__main__':main()

