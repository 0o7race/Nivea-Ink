"""Start the C1 CLI on an isolated loopback port with a synthetic calendar."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

from bridge import now
from calendar_source import ZONE
from test_calendar import ics, event
from test_m5 import wire

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        address = probe.getsockname()
    key = secrets.token_urlsafe(32)
    env = dict(os.environ, NIVEA_BRIDGE_PAIRING_KEY=key)
    today = now().astimezone(ZONE).strftime("%Y%m%d")
    (folder / "calendar.ics").write_bytes(ics(event(
        "smoke", f"DTSTART;VALUE=DATE:{today}", "C1 host fixture")).encode())
    config = folder / "calendar.json"
    config.write_text('{"path":"calendar.ics"}', encoding="utf-8")
    command = [sys.executable, "-B", "bridge.py", "--no-media", "--stop-on-stdin",
               "--calendar-config", str(config), "--codex-home", tmp,
               "--github-config", str(folder / "absent.json"), "--port", str(address[1])]
    with subprocess.Popen(command, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            deadline = time.monotonic() + 15
            while child.poll() is None and time.monotonic() < deadline:
                try:
                    response = wire(address, key, "calendar/today")
                    if b"200" in response.splitlines()[0]:
                        break
                except OSError:
                    pass
                time.sleep(0.25)
            else:
                raise SystemExit("FAIL: CLI did not serve the ICS fixture")
            packet = json.loads(response.split(b"\r\n\r\n", 1)[1])
            assert packet["data"]["events"][0]["title"] == "C1 host fixture"
            assert b"401" in wire(address, "invalid", "calendar/today").splitlines()[0]
            subprocess.run([sys.argv[1]],input=response,check=True)
        finally:
            if child.poll() is None:
                try:
                    child.communicate(b"stop\n", timeout=16)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
        assert child.returncode == 0
print("PASS Bridge 0.1.9 CLI, synthetic ICS, Bearer rejection, real HTTP, W2/W3 receiver + TODAY projection, orderly stop")
