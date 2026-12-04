"""Account-only evidence for gaps in a Codex daily profile."""
import base64
from bisect import bisect_right
import datetime as dt
import http.client
import json
import re
import urllib.error
import urllib.request


class EvidenceError(ValueError):
    """Messages are fixed categories safe for the diagnostic endpoint."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch_profile(auth):
    # Routing hint from the SAME access token. The server authenticates it.
    try:
        token = auth['authToken']
        if auth['authMethod'] != 'chatgpt' or not isinstance(token, str):
            raise ValueError()
        payload = token.split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        account = claims['https://api.openai.com/auth']['chatgpt_account_id']
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', account):
            raise ValueError()
    except (TypeError, IndexError, KeyError, ValueError):
        raise EvidenceError('WHAM account credential unavailable') from None
    request = urllib.request.Request('https://chatgpt.com/backend-api/wham/profiles/me',
                                     headers={'Authorization': 'Bearer ' + token,
                                              'ChatGPT-Account-Id': account,
                                              'Accept': 'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=8) as response:
            if response.status != 200:
                raise EvidenceError('WHAM request failed')
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise EvidenceError('WHAM invalid response')
        return json.loads(raw)
    except urllib.error.HTTPError as err:
        err.close()
        raise EvidenceError('WHAM request failed') from None
    except (OSError, http.client.HTTPException):
        raise EvidenceError('WHAM request failed') from None
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise EvidenceError('WHAM invalid response') from None


def valid_count(value):
    return type(value) is int and 0 <= value <= 9007199254740991


def buckets(rows, date_key, today):
    if not isinstance(rows, list):
        raise ValueError()
    values = {}
    for row in rows:
        day = dt.date.fromisoformat(row[date_key])
        value = row['tokens']
        if day.isoformat() != row[date_key] or day > today or day in values or not valid_count(value):
            raise ValueError()
        values[day] = value
    return values


def verify_rpc_snapshot(profile, confirmed, today):
    try:
        summary = confirmed['summary']
        if not valid_count(summary['lifetimeTokens']) or summary != profile['summary']:
            raise ValueError()
        first, second = profile['dailyUsageBuckets'], confirmed['dailyUsageBuckets']
        if buckets(first, 'startDate', today) != buckets(second, 'startDate', today):
            raise ValueError()
        # Preserve checks for any additional per-day metadata while ignoring row order.
        if {row['startDate']: row for row in first} != {row['startDate']: row for row in second}:
            raise ValueError()
    except (ValueError, KeyError, TypeError, OverflowError):
        raise EvidenceError('WHAM snapshot mismatch') from None


def reconstruct(profile, wham, zone, observed):
    """Return a new RPC profile and its server generation time, or reject it."""
    today = observed.astimezone(zone).date()
    try:
        stats, meta = wham['stats'], wham['metadata']
        generated = dt.datetime.fromisoformat(meta['generated_at'])
        cutoff = dt.date.fromisoformat(meta['stats_as_of'])
        if (meta['stats_error'] not in (None, '') or cutoff.isoformat() != meta['stats_as_of']
                or cutoff not in (today, today - dt.timedelta(days=1))
                or generated.tzinfo is None or generated.astimezone(zone).date() != today
                or generated > observed + dt.timedelta(seconds=120)):
            raise EvidenceError('WHAM snapshot date mismatch')
        daily = buckets(stats['daily_usage_buckets'], 'start_date', cutoff)
        anchors = buckets(stats['cumulative_daily_usage_buckets'], 'start_date', cutoff)
        total = stats['lifetime_tokens']
        if (not valid_count(total) or total != profile['summary']['lifetimeTokens']
                or daily != buckets(profile['dailyUsageBuckets'], 'startDate', today)):
            raise EvidenceError('WHAM snapshot mismatch')
    except EvidenceError:
        raise
    except (ValueError, KeyError, TypeError, OverflowError):
        raise EvidenceError('WHAM invalid response') from None

    # C(day) is inclusive. Validate EVERY anchor interval against the explicit
    # daily rows before using any one interval to infer missing coordinates.
    days = sorted(daily)
    prefix = [0]
    for day in days:
        prefix.append(prefix[-1] + daily[day])
    required = {today - dt.timedelta(days=i) for i in range(1, 8)} - daily.keys()
    inferred = {}
    previous = None
    prev_value = prev_index = 0
    for end, value in sorted(anchors.items()):
        index = bisect_right(days, end)
        residual = value - prev_value - (prefix[index] - prefix[prev_index])
        if residual < 0 or value > total:
            raise EvidenceError('WHAM cumulative conflict')
        if previous is not None:
            unknown = (end - previous).days - (index - prev_index)
            if unknown == 0 and residual:
                raise EvidenceError('WHAM cumulative conflict')
            if unknown == 1 or residual == 0:
                for day in required:
                    if previous < day <= end:
                        inferred[day] = residual
        previous, prev_value, prev_index = end, value, index
    if not anchors or prev_value + prefix[-1] - prefix[prev_index] != total:
        raise EvidenceError('WHAM cumulative conflict')
    if inferred.keys() != required:
        raise EvidenceError('WHAM insufficient cumulative evidence')
    additions = [dict(startDate=day.isoformat(), tokens=value) for day, value in sorted(inferred.items())]
    return dict(profile, dailyUsageBuckets=profile['dailyUsageBuckets'] + additions), generated
