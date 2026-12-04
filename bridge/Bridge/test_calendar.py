import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import bridge
from calendar_source import Collector, KIND, project, read_events, ZONE
from test_m5 import loopback, wire

def ics(*events):
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Nivea Ink//TEST//EN\r\n"
            + "".join("BEGIN:VEVENT\r\n" + e + "\r\nEND:VEVENT\r\n" for e in events)
            + "END:VCALENDAR\r\n")

def event(uid, lines, title="Task"):
    return f"UID:{uid}\r\nSUMMARY:{title}\r\n{lines}"

class CalendarTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.config = self.folder / "calendar.json"
        self.path = self.folder / "calendar.ics"
        self.store = bridge.Store()
        self.calendar = Collector(self.config, self.store)
        self.clock = bridge.now().replace(microsecond=0) - dt.timedelta(seconds=10)

    def select(self, path="calendar.ics"):
        self.config.write_text(json.dumps(dict(path=path)), encoding="utf-8")

    def file(self, *events):
        self.path.write_bytes(ics(*events).encode("utf-8"))

    def status(self):
        return self.store.snapshot()["modules"][KIND]["status"]

    def test_states_and_switch(self):
        self.calendar.poll(self.clock)
        self.assertEqual(self.status(), "no_data")
        self.assertEqual(self.store.errors[KIND], "Calendar not configured")
        self.select()
        self.calendar.poll(self.clock)
        self.assertEqual(self.status(), "no_data")
        self.assertIn("unreadable", self.store.errors[KIND])
        self.file()
        self.calendar.poll(self.clock)
        self.assertEqual(self.status(), "live")
        self.assertEqual(self.store.data[KIND]["data"]["events"], [])
        original = self.store.data[KIND]
        self.path.write_text("partial", encoding="utf8")
        self.calendar.poll(self.clock + dt.timedelta(seconds=1))
        self.assertEqual(self.status(), "cached")
        self.assertEqual(self.store.data[KIND], original)
        self.file()
        self.calendar.poll(self.clock + dt.timedelta(seconds=2))
        self.assertEqual(self.status(), "live")
        self.select("different.ics")
        self.calendar.poll(self.clock + dt.timedelta(seconds=3))
        self.assertEqual(self.status(), "no_data")

    def test_timezones_spanning_and_next(self):
        self.file(
            event("a","DTSTART;VALUE=DATE:20261203","全天"),
            event("b","DTSTART;TZID=America/New_York:20261202T100000\r\nDURATION:PT2H"),
            event("c","DTSTART:20261203T140000\r\nDTEND:20261203T143000","你好\\,世\r\n 界"),
            event("d","DTSTART:20261203T230000Z\r\nDURATION:PT1H"),
            event("e","DTSTART:20261203T140000\r\nDURATION:PT1H\r\nRRULE:FREQ=DAILY"))
        when = dt.datetime(2026,12,3,13,0,tzinfo=ZONE)
        data, upcoming = project(read_events(self.path), when)
        self.assertEqual([r["title"] for r in data["events"]], ["Task","全天","你好,世界"])
        self.assertEqual(data["events"][0]["startAt"], "2026-12-02T15:00:00+00:00")
        self.assertEqual(data["events"][1]["endDate"], "2026-12-04")
        self.assertEqual(upcoming, data["events"][2])
        data, upcoming = project(read_events(self.path), when + dt.timedelta(hours=12))
        self.assertEqual(len(data["events"]), 1)
        self.assertEqual(upcoming, data["events"][0])

    def test_file_edit_and_unchanged_midnight_rollover(self):
        from unittest.mock import patch
        self.select()
        early = dt.datetime(2026, 12, 3, 23, 59, tzinfo=ZONE)
        late = early + dt.timedelta(minutes=2)
        self.file(event("tomorrow", "DTSTART:20261204T020000\r\nDURATION:PT1H"))
        with patch.object(bridge, "now", return_value=early):
            self.calendar.poll(early)
            self.assertEqual(self.store.data[KIND]["data"]["events"], [])
            self.assertEqual(self.store.snapshot()["calendarNext"]["title"], "Task")
        with patch.object(bridge, "now", return_value=late):
            self.assertEqual(self.status(), "stale")
            self.calendar.poll(late)
            self.assertEqual(len(self.store.data[KIND]["data"]["events"]), 1)
            self.file()
            self.calendar.poll(late + dt.timedelta(seconds=1))
            self.assertEqual(self.store.data[KIND]["data"]["events"], [])
            self.assertIsNone(self.store.snapshot()["calendarNext"])

    def test_bearer_and_w23_projection(self):
        self.select()
        day = self.clock.astimezone(ZONE).strftime("%Y%m%d")
        self.file(event("current",f"DTSTART;VALUE=DATE:{day}","C1 host fixture"))
        self.calendar.poll(self.clock)
        with loopback(self.store) as (addr, key):
            self.assertIn(b"401", wire(addr,"invalid","calendar/today").splitlines()[0])
            raw = wire(addr,key,"calendar/today")
            self.assertIn(b"200", raw.splitlines()[0])
            self.assertEqual(json.loads(raw.split(b"\r\n\r\n",1)[1])["source"], "computer")
            host = os.environ.get("NIVEA_C1_HOST")
            if host:
                subprocess.run([host],input=raw,check=True)
            self.path.unlink()
            self.calendar.poll(self.clock + dt.timedelta(seconds=1))
            self.assertIn(b"X-Nivea-Status: cached", wire(addr,key,"calendar/today"))

