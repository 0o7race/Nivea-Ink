"""Bounded, read-only month-grid and selected-day projection for H716."""
import datetime as dt
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Shanghai")
EPOCH = dt.date(1970, 1, 1).toordinal()
CELLS = 42
PAGE_SIZE = 3
MAX_BODY = 4096
MAX_EVENTS = 100_000  # Above the possible VEVENT count in the 2 MiB ICS input.
STALE_AFTER = dt.timedelta(seconds=90)
NO_SCOPE = "0" * 32


def read_query(query):
    fields = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=3)
    if fields.keys() != {"first", "day", "offset"} or any(
        len(v) != 1 or len(v[0]) > 8 for v in fields.values()
    ):
        raise ValueError("invalid calendar query")
    first, day, offset = (int(fields[key][0]) for key in ("first", "day", "offset"))
    if any(fields[key][0] != str(value)
           for key, value in zip(("first", "day", "offset"), (first, day, offset))):
        raise ValueError("invalid calendar query")
    if not (1 <= EPOCH + first <= dt.date.max.toordinal() - (CELLS - 1)
            and first <= day < first + CELLS and 0 <= offset < MAX_EVENTS
            and offset % PAGE_SIZE == 0):
        raise ValueError("invalid calendar range")
    return first, day, offset


def project(snapshot, clock, first, day, offset):
    state, scope, at, events = snapshot
    if state == "ready" and clock - at >= STALE_AFTER:
        state = "cached"
    counts = [] if at is None else [0] * CELLS
    rows = []
    end_grid = first + CELLS
    total = 0
    for start, end, event in events:
        all_day = event["allDay"]
        if all_day:
            begin = start.toordinal() - EPOCH
            end_date = end.toordinal() - EPOCH
            end_exclusive = end_date
        else:
            local_start, local_end = start.astimezone(ZONE), end.astimezone(ZONE)
            begin = local_start.date().toordinal() - EPOCH
            end_date = local_end.date().toordinal() - EPOCH
            ends_at_midnight = local_end.time() == dt.time()
            end_exclusive = end_date + (not ends_at_midnight)
        for cell in range(max(first, begin), min(end_grid, end_exclusive)):
            counts[cell - first] += 1
        if not begin <= day < end_exclusive:
            continue
        if offset <= total < offset + PAGE_SIZE:
            start_minute = end_minute = None
            if not all_day:
                if begin == day:
                    start_minute = local_start.hour * 60 + local_start.minute
                if end_date == day:
                    end_minute = local_end.hour * 60 + local_end.minute
                elif ends_at_midnight and end_date == day + 1:
                    end_minute = 1440
            # Bound encoded bytes without splitting a UTF-8 character.
            title = event["title"]
            encoded = title.encode("utf-8")
            if len(encoded) > 256:
                title = encoded[:253].decode("utf-8", "ignore") + "…"
            rows.append(dict(title=title, allDay=all_day, spans=(end_exclusive - begin > 1),
                             start=start_minute, end=end_minute))
        total += 1
    if state == "ready" and not total:
        state = "empty"
    return dict(version=1, timezone=ZONE.key, first=first, day=day, offset=offset,
                state=state, scope=scope, updatedAt=at.isoformat(timespec="milliseconds") if at else None,
                counts=counts, total=total, events=rows)
