import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest

import bridge
from calendar_range import EPOCH, MAX_BODY
from test_calendar import event, ics
from test_m5 import loopback, wire
from calendar_source import Collector


def day(year, month, date):
    return dt.date(year, month, date).toordinal() - EPOCH


FIRST = day(2025, 12, 29)
DUE = day(2026, 1, 1)
CLOCK = dt.datetime(2026, 1, 1, 1, tzinfo=dt.timezone.utc)


class CalendarRangeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "fixture.ics"
        self.config = self.path.with_suffix(".json")
        self.store = bridge.Store()
        self.collector = Collector(self.config, self.store)
        self.addCleanup(self._unpatch)
        self.previous_clock = bridge.now
        self.clock = CLOCK
        bridge.now = lambda: self.clock

    def _unpatch(self):
        bridge.now = self.previous_clock

    def fixture(self):
        self.config.write_text('{"path":"fixture.ics"}', encoding="utf8")
        self.path.write_bytes(ics(
            event("a", "DTSTART;VALUE=DATE:20251230\r\nDTEND;VALUE=DATE:20260102",
                  "跨年全天事项"),
            event("b", "DTSTART:20251231T230000\r\nDTEND:20260101T010000", "夜间维护"),
            event("c", "DTSTART;TZID=America/New_York:20251231T120000\r\nDURATION:PT1H",
                  "异地协作计划 · " * 30),
            event("d", "DTSTART:20260101T110000\r\nDURATION:PT1H", "项目日程"),
            event("e", "DTSTART:20260101T100000Z\r\nDTEND:20260101T160000Z", "午夜结束"),
            event("f", "DTSTART:20260131T213000\r\nDTEND:20260202T010000", "跨月研讨"),
            event("g", "DTSTART;VALUE=DATE:20260208", "网格最后一格"),
        ).encode("utf8"))
        self.collector.poll(self.clock)

    def get(self, address, key, selected=DUE, offset=0, name=None, first=FIRST):
        raw = wire(address, key, f"calendar/range?first={first}&day={selected}&offset={offset}")
        header, payload = raw.split(b"\r\n\r\n", 1)
        self.assertIn(b" 200 ", header.splitlines()[0])
        self.assertLessEqual(len(payload), MAX_BODY)
        out = os.environ.get("CAL_EVENT_FIXTURES")
        if out and name:
            Path(out, name + ".http").write_bytes(raw)
        return json.loads(payload)

    def test_ics_http_and_wire_compatibility(self):
        self.fixture()
        with loopback(self.store) as (address, key):
            before = [wire(address, key, path).split(b"\r\n\r\n", 1)[1]
                      for path in ("calendar/today", "snapshot")]
            self.assertIn(b" 401 ", wire(address, "", f"calendar/range?first={FIRST}&day={DUE}&offset=0").splitlines()[0])
            for query in ("", "?first=0&day=42&offset=0", "?first=0&day=0&offset=1",
                          "?first=0&day=0&offset=0&extra=1", "?first=-719163&day=-719163&offset=0"):
                self.assertIn(b" 400 ", wire(address, key, "calendar/range" + query).splitlines()[0])
            current = self.get(address, key, name="ready")
            self.assertEqual((current["state"], current["total"]), ("ready", 5))
            self.assertEqual(len(current["counts"]), 42)
            self.assertEqual(current["counts"][:5], [0, 1, 2, 5, 0])
            self.assertEqual(current["counts"][-1], 1)
            self.assertEqual(current["counts"][day(2026, 2, 1) - FIRST], 1)
            self.assertEqual(current["counts"][day(2026, 2, 2) - FIRST], 1)
            self.assertEqual(current["events"][0], dict(title="跨年全天事项", allDay=True,
                                                      spans=True, start=None, end=None))
            self.assertEqual((current["events"][1]["start"], current["events"][1]["end"]),
                             (None, 60))
            self.assertEqual(current["events"][2]["start"], 60)
            self.assertTrue(current["events"][2]["title"].endswith("…"))
            page = self.get(address, key, offset=3, name="page2")
            self.assertEqual(page["total"], 5)
            self.assertEqual(page["events"][1]["end"], 1440)
            empty = self.get(address, key, selected=DUE + 1, name="empty")
            self.assertEqual((empty["state"], empty["total"], empty["events"]), ("empty", 0, []))
            spillover = self.get(address, key, selected=FIRST + 41, name="spillover")
            self.assertEqual(spillover["total"], 1)
            next_month = self.get(address, key, selected=day(2026, 2, 1),
                                  first=day(2026, 1, 26), name="next-month")
            self.assertEqual(next_month["total"], 1)
            after = [wire(address, key, path).split(b"\r\n\r\n", 1)[1]
                     for path in ("calendar/today", "snapshot")]
            self.assertEqual(before, after)
            self.assertIn("calendarNext", json.loads(after[1]))
            self.path.write_text("incomplete", encoding="utf8")
            self.collector.poll(self.clock)
            self.assertEqual(self.get(address, key, name="cached"), dict(current, state="cached"))

    def test_states_validation_time_and_source_switch(self):
        with loopback(self.store) as (address, key):
            self.assertEqual(self.get(address, key, name="unconfigured")["state"], "unconfigured")
            self.config.write_text('{"path":"missing.ics"}', encoding="utf8")
            self.collector.poll(self.clock)
            self.assertEqual(self.get(address, key, name="error")["state"], "error")
            self.fixture()
            ready = self.get(address, key)
            self.path.write_text("incomplete", encoding="utf8")
            self.clock += dt.timedelta(seconds=25)
            self.collector.poll(self.clock)
            cached = self.get(address, key)
            self.assertEqual(cached, dict(ready, state="cached"))
            self.fixture()
            healthy = self.get(address, key)
            self.clock += dt.timedelta(seconds=90)
            self.assertEqual(self.get(address, key), dict(healthy, state="cached"))
            self.config.write_text('{"path":"third.ics"}', encoding="utf8")
            self.collector.poll(self.clock)
            switched = self.get(address, key)
            self.assertEqual((switched["state"], switched["counts"]), ("error", []))
            self.assertNotEqual(switched["scope"], ready["scope"])

    def test_more_than_legacy_today_limit(self):
        self.config.write_text('{"path":"fixture.ics"}', encoding="utf8")
        self.path.write_bytes(ics(*(
            event(str(i), "DTSTART;VALUE=DATE:20260101", "样本") for i in range(70)
        )).encode("utf8"))
        self.collector.poll(self.clock)
        with loopback(self.store) as (address, key):
            page = self.get(address, key, offset=69)
            self.assertEqual((page["total"], len(page["events"]), page["counts"][3]), (70, 1, 70))


if __name__ == "__main__":
    unittest.main()
