"""Read one local iCalendar file and publish the existing calendar.today packet."""
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from icalendar import Calendar
from calendar_range import NO_SCOPE, ZONE

KIND = "calendar.today"
UTC = dt.timezone.utc
POLL_SECONDS = 20
HEARTBEAT = dt.timedelta(minutes=5)
MAX_BYTES = 2 * 1024 * 1024


def instant(value, prop):
    if value.tzinfo is None:
        if prop.params.get("TZID"):
            raise ValueError("Unresolved event time zone")
        value = value.replace(tzinfo=ZONE)
    return value.astimezone(UTC)


def read_events(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Calendar is too large")
    cal = Calendar.from_ical(raw.decode("utf-8-sig"))
    result = {}
    for event in cal.walk("VEVENT"):
        if str(event.get("STATUS", "")).upper() == "CANCELLED" or any(
            key in event for key in ("RRULE", "RDATE", "EXDATE", "RECURRENCE-ID")
        ):
            continue
        if event.errors:
            raise ValueError("Invalid event property")
        uid = str(event.get("UID", "")).strip()
        if not uid:
            raise ValueError("Missing event UID")
        key = sha256(uid.encode("utf-8")).hexdigest()
        title = " ".join(str(event.get("SUMMARY", "")).split()).replace(chr(0), "")[:256].strip() or "Untitled event"
        start = event.decoded("DTSTART")
        end = event.decoded("DTEND") if "DTEND" in event else None
        whole_day = not isinstance(start, dt.datetime)
        if end is None:
            duration = event.decoded("DURATION") if "DURATION" in event else (dt.timedelta(days=1) if whole_day else None)
            if duration is None:
                raise ValueError("Timed event requires DTEND or DURATION")
            end = start + duration
        if isinstance(end, dt.datetime) == whole_day:
            raise ValueError("Inconsistent event dates")
        if not whole_day:
            start = instant(start, event["DTSTART"])
            end = instant(end, event.get("DTEND", event["DTSTART"]))
        if end <= start:
            raise ValueError("Invalid event interval")
        if key in result:
            raise ValueError("Duplicate event UID")
        result[key] = (start, end, dict(id=key, title=title, allDay=whole_day))
    return sorted(result.values(), key=lambda row: (
        dt.datetime.combine(row[0], dt.time.min, ZONE).astimezone(UTC)
        if row[2]["allDay"] else row[0], row[2]["id"]))


def project(events, clock):
    today = clock.astimezone(ZONE).date()
    tomorrow = today + dt.timedelta(days=1)
    midnight, next_midnight = (dt.datetime.combine(day, dt.time.min, ZONE) for day in (today, tomorrow))
    rows = []
    upcoming = None
    for start, end, event in events:
        if event["allDay"]:
            if start < tomorrow and end > today:
                rows.append(dict(event, startDate=start.isoformat(), endDate=end.isoformat()))
        else:
            row = dict(event, startAt=start.isoformat(), endAt=end.isoformat())
            if upcoming is None and start > clock:
                upcoming = row
            if start < next_midnight and end > midnight:
                rows.append(row)
    return dict(date=today.isoformat(), timezone=ZONE.key, events=rows[:64]), upcoming


class Collector:
    def __init__(self, config, store):
        self.config, self.store = config, store
        self.path = self.signature = None
        self.events = []
        self.range_scope = NO_SCOPE

    def range_failure(self, state, use_cache=False):
        with self.store.lock:
            _, old_scope, at, events = self.store.calendar_range
            if use_cache and old_scope == self.range_scope and at:
                self.store.calendar_range = ("cached", old_scope, at, events)
            else:
                self.store.calendar_range = (state, self.range_scope, None, ())

    def source(self):
        try:
            config = json.loads(self.config.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return None
        location = config.get("path", "") if isinstance(config, dict) else None
        if location == "":
            return None
        if not isinstance(location, str) or not location.strip():
            raise ValueError("Invalid local calendar path")
        path = Path(location).expanduser()
        path = path if path.is_absolute() else self.config.parent / path
        if path.suffix.lower() != ".ics" or str(path).startswith(("\\\\", "//")):
            raise ValueError("Expected a local ICS file")
        return path

    def reset(self, path):
        self.path, self.signature = path, None
        self.events = []
        self.range_scope = uuid4().hex if path is not None else NO_SCOPE
        with self.store.lock:
            self.store.data.pop(KIND, None)
            self.store.calendar_next = None
            self.store.calendar_range = ("error", self.range_scope, None, ())

    def poll(self, clock):
        try:
            path = self.source()
        except (OSError, ValueError):
            self.store.error(KIND, "Calendar configuration unreadable")
            self.range_failure("error")
            return
        if path != self.path:
            self.reset(path)
        if path is None:
            self.store.error(KIND, "Calendar not configured")
            self.range_failure("unconfigured")
            return
        try:
            info = path.stat()
            signature = (info.st_mtime_ns, info.st_size, info.st_ino)
            changed = signature != self.signature
            if changed:
                events = read_events(path)
                if events != self.events:
                    self.range_scope = uuid4().hex
                self.events = events
                self.signature = signature
            data, upcoming = project(self.events, clock)
            with self.store.lock:
                old = self.store.data.get(KIND)
                if not old or changed or data != old["data"] or clock - dt.datetime.fromisoformat(old["updatedAt"]) >= HEARTBEAT:
                    self.store.put(dict(type=KIND, source="computer", schemaVersion=1,
                                        updatedAt=clock.isoformat(timespec="milliseconds"), data=data))
                self.store.calendar_next = upcoming
                self.store.error(KIND)
                self.store.calendar_range = ("ready", self.range_scope, clock, self.events)
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            self.store.error(KIND, "Calendar file unreadable or invalid")
            self.range_failure("error", use_cache=True)


def run(store, stop, config, clock):
    collector = Collector(config, store)
    while not stop.is_set():
        collector.poll(clock())
        stop.wait(POLL_SECONDS)
