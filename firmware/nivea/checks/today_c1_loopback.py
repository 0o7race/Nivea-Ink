"""Exercise unmodified Bridge 0.1.9 ICS and HTTP with the new firmware host receiver."""
import datetime as dt
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from bridge import Store, now
from calendar_source import Collector, ZONE
from test_calendar import ics, event
from test_m5 import loopback, wire

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    config = root / "calendar.json"
    file = root / "calendar.ics"
    metadata = root / "metadata.http"
    store = Store()
    collector = Collector(config, store)
    with loopback(store) as (address, key):
        assert b"401" in wire(address, "invalid", "snapshot").splitlines()[0]

        def check(scenario):
            collector.poll(now())
            metadata.write_bytes(wire(address, key, "snapshot"))
            subprocess.run([sys.argv[2], "--today-wire", str(metadata), scenario],
                           input=wire(address, key, "calendar/today"), check=True)

        check("unconfigured")
        config.write_text('{"path":"calendar.ics"}', encoding="utf-8")
        check("error")
        file.write_bytes(ics().encode())
        check("empty")
        day = now().astimezone(ZONE).date()
        tomorrow = day + dt.timedelta(days=1)
        file.write_bytes(ics(
            event("today", f"DTSTART;VALUE=DATE:{day:%Y%m%d}", "Today all day"),
            event("next", f"DTSTART:{tomorrow:%Y%m%d}T090000\r\nDURATION:PT1H", "Tomorrow timed"),
        ).encode())
        check("ready")
        file.write_bytes(b"invalid ICS")
        check("cached")
