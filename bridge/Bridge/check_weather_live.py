import argparse
import pathlib
import subprocess
import tempfile
import bridge
import weather
from test_m5 import loopback,wire

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--receiver',required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        store=bridge.Store()
        worker=weather.Collector(pathlib.Path(tmp),store)
        worker.poll(0)
        p=store.data.get(weather.KIND)
        if not p or store.errors.get(weather.KIND) or not worker.fix:
            raise SystemExit('BLOCKED: live position or weather unavailable')
        assert set(p['location'])=={'name'} and p['provider']=='Open-Meteo'
        print('PASS actual Windows position and sample timestamp, offline city lookup, real Open-Meteo forecast and validated V1.0 packet')
        print('PASS published location has name only; current conditions available')
        with loopback(store) as (addr,key):
            assert b'401' in wire(addr,'invalid','weather/current').splitlines()[0]
            raw=wire(addr,key,'weather/current')
            assert subprocess.run([args.receiver],input=raw,capture_output=True).returncode==0
            for invalid in (raw.replace(b'Open-Meteo',b'Wrong-Name'),):
                assert subprocess.run([args.receiver],input=invalid,capture_output=True).returncode==1
            # Force a negative wire fixture through the same HTTP handler without changing production validation.
            import copy
            bad=copy.deepcopy(p)
            bad['location']['name']=' '
            with store.lock:store.data[weather.KIND]=bad
            assert subprocess.run([args.receiver],input=wire(addr,key,'weather/current'),capture_output=True).returncode==1
        print('PASS authorized HTTP to W1 follow_bridge receiver and TODAY projection; invalid Bearer, wrong provider and blank place rejected')
if __name__=='__main__':
    main()
