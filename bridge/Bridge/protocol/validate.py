"""Reference host-side validation. Firmware can implement equivalent checks."""
import argparse
import datetime as dt
import json
import pathlib
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from jsonschema import Draft202012Validator, FormatChecker

ROOT = pathlib.Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / 'nivea-ink.schema.json').read_text(encoding='utf-8'))
Draft202012Validator.check_schema(SCHEMA)
TYPES = {SCHEMA['$defs'][r['$ref'].split('/')[-1]]['properties']['type']['const']: r for r in SCHEMA['oneOf']}
MAX_BYTES = 65536
UTC = dt.timezone.utc
class Invalid(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(f'{code}: {detail}')
def check(condition, code, detail):
    if not condition:
        raise Invalid(code, detail)
def pairs(items):
    result = {}
    for k, v in items:
        check(k not in result, 'JSON', f'duplicate key {k}')
        result[k] = v
    return result
def reject_constant(value):
    raise Invalid('JSON', f'nonfinite value {value}')
def load(raw):
    check(len(raw) <= MAX_BYTES, 'SIZE', 'maximum 65536 bytes')
    try:
        x = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=reject_constant)
        # Reject lone surrogates and overflow exponent values, too.
        json.dumps(x, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, Invalid):
            raise
        raise Invalid('JSON', str(exc)) from exc
    return x
def stamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def day(s):
    return dt.date.fromisoformat(s)
def zone(s):
    try:
        return ZoneInfo(s)
    except (ZoneInfoNotFoundError, ValueError):
        raise Invalid('TIMEZONE', s)
def validate(x):
    check(isinstance(x, dict), 'SCHEMA', 'root must be object')
    check(type(x.get('schemaVersion')) in (int, float) and x['schemaVersion'] == 1, 'VERSION', 'expected integer 1')
    t = x.get('type')
    check(isinstance(t, str) and t in TYPES, 'TYPE', 'unsupported type')
    # Select branch to provide useful field paths rather than generic oneOf error.
    branch = {'$defs': SCHEMA['$defs'], **TYPES[t]}
    v = Draft202012Validator(branch, format_checker=FormatChecker())
    err = next(v.iter_errors(x), None)
    if err:
        raise Invalid('SCHEMA', f'{err.json_path}: {err.message}')
    d, updated = x['data'], stamp(x['updatedAt'])
    if t == 'codex.usage':
        z = zone(d['timezone'])
        end = updated.astimezone(z).date() - dt.timedelta(days=1)
        dates = [day(v['date']) for v in d['dailyLast7Days']]
        check(dates == [end-dt.timedelta(days=6-i) for i in range(7)], 'USAGE_DATES', 'seven completed local calendar days')
        vals = [v['tokens'] for v in d['dailyLast7Days']]
        check(d['yesterday'] == vals[-1] and d['last7Days'] == sum(vals) and d['accountTotal'] >= d['last7Days'] + (d['today'] or 0), 'USAGE_TOTAL', 'inconsistent aggregates')
    elif t == 'codex.feed':
        rows = d['messages']; ids = [r['id'] for r in rows]; times = [stamp(r['occurredAt']) for r in rows]
        check(len(ids) == len(set(ids)), 'FEED_IDS', 'duplicate message id')
        check(all(a >= b for a,b in zip(times,times[1:])), 'FEED_ORDER', 'newest first')
        check(all(v <= updated for v in times), 'FEED_TIME', 'message later than snapshot')
    elif t == 'music.current' and d['track'] is not None:
        a,b = d['track']['positionMs'],d['track']['durationMs']
        check(a is None or b is None or a <= b, 'MUSIC_POSITION', 'position exceeds duration')
    elif t == 'weather.current':
        a,b = d.get('todayLowC'),d.get('todayHighC')
        check(a is None or b is None or a <= b, 'WEATHER_RANGE', 'low exceeds high')
        if 'forecast' in x:
            f = x['forecast']
            local = updated.astimezone(zone(f['timezone'])).date()
            check(day(f['localDate']) == local, 'WEATHER_DATE', 'local date differs from weather observation')
            for i, row in enumerate(f['days'], 1):
                check(day(row['date']) == local + dt.timedelta(days=i), 'WEATHER_DATE', 'forecast dates must be consecutive')
                low, high = row['lowC'], row['highC']
                check(low is None or high is None or low <= high, 'WEATHER_RANGE', 'low exceeds high')
        loc = x['location']
        check(('latitude' in loc) == ('longitude' in loc), 'WEATHER_LOCATION', 'coordinate pair required')
    elif t == 'calendar.today':
        z = zone(d['timezone']); date = day(d['date']); next_day = date+dt.timedelta(days=1)
        check(date == updated.astimezone(z).date(), 'CALENDAR_DAY', 'snapshot date differs from local update day')
        ids = [r['id'] for r in d['events']]
        check(len(ids) == len(set(ids)), 'CALENDAR_IDS', 'duplicate event id')
        start = dt.datetime.combine(date,dt.time.min,z).astimezone(UTC)
        end = dt.datetime.combine(next_day,dt.time.min,z).astimezone(UTC)
        for r in d['events']:
            if r['allDay']:
                a,b=day(r['startDate']),day(r['endDate']); lo,hi=date,next_day
            else:
                a,b=stamp(r['startAt']),stamp(r['endAt']); lo,hi=start,end
            check(a < b,'CALENDAR_INTERVAL','end must be later than start')
            check(a < hi and b > lo,'CALENDAR_DAY','event does not intersect snapshot day')
    elif t == 'github.repositories':
        rows = d['repositories']
        check(len(json.dumps(x, ensure_ascii=False, separators=(',', ':')).encode()) <= 16384,
              'SIZE', 'GitHub maximum 16384 bytes')
        check(len({r['id'] for r in rows}) == len(rows), 'GITHUB_IDS', 'duplicate repo id')
        blank = not rows and all(d[k] is None for k in ('owned', 'stars', 'forks')) and not d['partial']
        check(d['state'] not in ('unconfigured', 'auth_failed') or blank, 'GITHUB_STATE', 'invalid error payload')
        check(d['state'] != 'ready' or d['account'] is not None, 'GITHUB_STATE', 'ready requires account')
        check(d['account'] is not None or blank, 'GITHUB_STATE', 'missing account')
        check(d['owned'] is None or d['owned'] >= len(rows), 'GITHUB_STATE', 'invalid owned count')
    elif t == 'device.status':
        a,b=d['storageFreeBytes'],d['storageTotalBytes']
        check(a is None or b is None or a <= b,'DEVICE_STORAGE','free exceeds total')
    return x

def validate_file(path):
    raw = path.read_bytes()
    packet = load(raw)
    if isinstance(packet, dict) and packet.get('type') == 'github.repositories':
        check(len(raw) <= 16384, 'SIZE', 'GitHub maximum 16384 bytes')
    return validate(packet)
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('files',nargs='*',type=pathlib.Path); parser.add_argument('--test',action='store_true'); args=parser.parse_args()
    if args.test:
        m=json.loads((ROOT/'tests/manifest.json').read_text(encoding='utf-8')); cases=[(v,'OK') for v in m['valid']]+[(v['file'],v['expected']) for v in m['invalid']]
    else:
        cases=[(v,'OK') for v in args.files]
    if not cases:
        parser.error('provide files or --test')
    passed=0
    for name,expected in cases:
        try:
            validate_file(ROOT/name if args.test else pathlib.Path(name)); actual='OK'; detail=''
        except Invalid as exc:
            actual=exc.code; detail=str(exc)
        good=actual==expected; passed+=good
        print(f'{"PASS" if good else "FAIL"} {name} expected={expected} actual={actual}' + (f' {detail}' if not good or not args.test else ''))
    print(f'{passed}/{len(cases)} passed')
    return int(passed!=len(cases))
if __name__=='__main__':
    sys.exit(main())
