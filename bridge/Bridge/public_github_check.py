"""Read public data once through the worker, authenticated HTTP and host receiver."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument('--bridge', type=Path, required=True)
parser.add_argument('--receiver', type=Path, required=True)
parser.add_argument('--github-config', type=Path, help='Check this public account without logging its identity')
args = parser.parse_args()
sys.path.insert(0, str(args.bridge.resolve()))
import bridge
import github_source as gh
from test_m5 import loopback, wire


class OnePoll(threading.Event):
    def wait(self, timeout=None):
        self.set()
        return True


store = bridge.Store()
with tempfile.TemporaryDirectory() as temp:
    config = args.github_config
    if config is None:
        config = Path(temp) / 'github.json'
        config.write_text(json.dumps({'username': 'octocat', 'repositories': ['Hello-World']}))
    with patch.dict(os.environ, NIVEA_GITHUB_TOKEN=''):
        gh.run(store, OnePoll(), config)

with loopback(store) as (address, key):
    snap_raw = wire(address, key, 'snapshot')
    assert b' 200 ' in snap_raw.splitlines()[0]
    snap = json.loads(snap_raw.split(b'\r\n\r\n', 1)[1])
    module = snap['modules']['github.repositories']
    raw = wire(address, key, 'github/repositories')
    assert b' 200 ' in raw.splitlines()[0]
    packet = json.loads(raw.split(b'\r\n\r\n', 1)[1])
    assert packet == module['snapshot']
    if packet['data']['state'] != 'ready':
        raise SystemExit(snap['errors'].get('github.repositories', packet['data']['state']))
    assert module['status'] == 'live' and b'X-Nivea-Status: live' in raw
    rows = packet['data']['repositories']
    if args.github_config is None:
        assert len(rows) == 1 and rows[0]['id'].lower() == 'hello-world'
        assert rows[0]['commit'] and rows[0]['activityAt']
    receiver = subprocess.run([str(args.receiver.resolve()), '--live-http', '9'], input=raw, capture_output=True)
    assert receiver.returncode == 0
print('PASS anonymous GitHub REST, production polling, Snapshot, authorized module and M6.1 firmware host projection.')
print('Public repositories returned:', len(rows))
