"""RSS collection independent of V1.0 device packets."""
from collections import Counter
import datetime as dt
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPException
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET

UTC = dt.timezone.utc
MAX_FEED = 8 * 1024 * 1024
MAX_SOURCES = 12
MAX_ITEMS = 20
MAX_CACHE = 2 * 1024 * 1024
MAX_WIRE = 32 * 1024
TIMEOUT = 18
DEFAULT_REFRESH_MINUTES = 45
NATURE_RSS = "https://www.nature.com/nature.rss"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")
NATURE_DATE = re.compile(r"^(?:Nature,\s+)?Published online:\s+([0-9]{1,2}) ([A-Za-z]+) ([0-9]{4})(?=\s*(?:[;,.]|$))")
HTML_START = re.compile(rb"<(?:!doctype\s+html|html)(?=[\s>])", re.I)
CHALLENGE_TITLE = re.compile(rb"<title(?:\s+[^>]*)?>\s*Client\s+Challenge\s*</title\s*>", re.I)


class ClientChallenge(ValueError):
    pass


@dataclass(frozen=True)
class Feed:
    id: str
    name: str
    url: str
    language: str
    category: str
    publisher: str | None = None


def utc_now():
    return dt.datetime.now(UTC)


def stamp(value=None):
    return (value or utc_now()).astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def instant(value):
    if isinstance(value, str):
        try:
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.astimezone(UTC) if parsed.tzinfo else None
        except (ValueError, OverflowError):
            pass
    return None


def published(value):
    try:
        try:
            when = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            when = parsedate_to_datetime(value)
        return stamp(when) if when.tzinfo else None
    except (ValueError, TypeError, OverflowError):
        return None


def publication_day(value):
    try:
        day = dt.date.fromisoformat(value)
        return value if day.isoformat() == value else None
    except (ValueError, TypeError):
        return None


def nature_publication_day(summary):
    found = NATURE_DATE.match(summary)
    if found:
        day, month, year = found.groups()
        try:
            return dt.date(int(year), MONTHS.index(month) + 1, int(day)).isoformat()
        except ValueError:
            pass
    return None


def url_parts(url, schemes):
    if not isinstance(url, str) or len(url) > 1024 or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError("invalid URL")
    p = urlsplit(url)
    if p.scheme not in schemes or not p.hostname or p.username is not None or p.password is not None:
        raise ValueError("invalid URL")
    _ = p.port
    return p


def article_url(value, base):
    p = url_parts(urljoin(base, value), ("https", "http"))
    host = p.netloc.lower()
    if (p.scheme, p.port) in (("https", 443), ("http", 80)):
        host = host.rsplit(":", 1)[0]
    bbc = p.hostname in ("www.bbc.co.uk", "bbc.co.uk", "www.bbc.com", "bbc.com")
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")
             and not (bbc and k.lower() in ("at_medium", "at_campaign", "at_campaign_type", "at_link_id",
                                            "at_link_type", "at_format", "at_bbc_team", "at_ptr_name"))]
    # Preserve the publisher's query order in the clickable link.
    link = urlunsplit((p.scheme, host, p.path or "/", urlencode(query), ""))
    identity_host = "www.bbc.com" if bbc and host == p.hostname else host
    identity = urlunsplit(("", identity_host, p.path or "/", urlencode(sorted(query)), ""))
    return link, identity


def config(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(16385)
    except FileNotFoundError:
        return (), DEFAULT_REFRESH_MINUTES, MAX_ITEMS, False
    if len(raw) > 16384:
        raise ValueError("configuration too large")
    obj = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(obj, dict) or set(obj) - {"feeds", "refreshMinutes", "maxItems", "balancePublishers"}:
        raise ValueError("invalid configuration")
    sources = obj.get("feeds", [])
    minutes = obj.get("refreshMinutes", DEFAULT_REFRESH_MINUTES)
    limit = obj.get("maxItems", MAX_ITEMS)
    balance = obj.get("balancePublishers", False)
    if (not isinstance(sources, list) or len(sources) > MAX_SOURCES or type(minutes) is not int or
            not 30 <= minutes <= 1440 or type(limit) is not int or not 10 <= limit <= MAX_ITEMS or
            type(balance) is not bool):
        raise ValueError("invalid configuration bounds")
    feeds = {}
    for item in sources:
        if not isinstance(item, dict) or set(item) - {"id", "name", "url", "language", "category", "enabled", "publisher"}:
            raise ValueError("invalid feed")
        enabled = item.get("enabled", True)
        ident = item.get("id", "")
        if type(enabled) is not bool or not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9-]{1,32}", ident):
            raise ValueError("invalid feed id or enabled flag")
        if ident in feeds:
            raise ValueError("duplicate feed id")
        publisher = item.get("publisher", ident)
        if not isinstance(publisher, str) or not re.fullmatch(r"[a-z0-9-]{1,32}", publisher):
            raise ValueError("invalid publisher id")
        name, category = item.get("name"), item.get("category")
        lang = item.get("language")
        if (any(not isinstance(v, str) or not v.strip() or not v.isprintable() or len(v) > limit
                for v, limit in ((name, 64), (category, 32), (lang, 16))) or not re.fullmatch(r"[A-Za-z0-9-]+", lang)):
            raise ValueError("invalid feed labels")
        url_parts(item.get("url"), ("https",))
        feeds[ident] = Feed(ident, name.strip(), item["url"], lang, category.strip(), publisher) if enabled else None
    return tuple(f for f in feeds.values() if f), minutes, limit, balance


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, _attrs):
        if tag in ("script", "style"):
            self.hidden = True
        if tag in ("p", "div", "li", "br"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False
        if tag in ("p", "div", "li"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean(raw, limit):
    parser = PlainText()
    parser.feed(raw[:16384])
    parser.close()
    plain = "".join(c if c.isprintable() else " " for c in "".join(parser.parts))
    return " ".join(plain.split())[:limit].strip()


class NoDtd(ET.TreeBuilder):
    def doctype(self, *_):
        raise ValueError("DTD not allowed")


def tag(node):
    return node.tag.rsplit("}", 1)[-1].lower()


def content(nodes, names):
    for name in names:
        for node in nodes:
            if tag(node) == name:
                raw = (node.text or "") + "".join(ET.tostring(child, encoding="unicode") for child in node)
                if raw.strip():
                    return raw
    return ""


def digest(value):
    return sha256(value.encode()).hexdigest()[:32]


def sorted_unique(rows, limit):
    selected, seen = [], set()
    for row in sorted(rows, key=lambda r: (r["publishedAt"] or r.get("_publicationDay", ""), r["id"]), reverse=True):
        keys = {row["id"], article_url(row["url"], "")[1]}
        summary = row["summary"]
        if len(summary) >= 48:
            keys.add((row["language"].lower(), row["title"].casefold(), summary.casefold()))
        if not keys & seen:
            selected.append(row)
        seen.update(keys)
        if len(selected) == limit:
            break
    return selected


def public_items(rows):
    return [{key: value for key, value in row.items() if not key.startswith("_")} for row in rows]


def balanced_items(rows, limit):
    available = Counter(row["_publisher"] for row in rows)
    # Recompute against the actual list size when there are insufficient distinct items.
    for size in range(limit, 0, -1):
        quota = size * 2 // 5
        if sum(min(n, quota) for n in available.values()) >= size:
            break
    else:
        return []

    selected, usage = set(), Counter()

    def take(pool, count):
        for row in pool:
            if not count or len(selected) == size:
                break
            ident, publisher = row["id"], row["_publisher"]
            if ident not in selected and usage[publisher] < quota:
                selected.add(ident)
                usage[publisher] += 1
                count -= 1

    if size >= 5:
        for category in ("technology", "science"):
            take((row for row in rows if row["category"].casefold() == category), 1)
    take((row for row in rows if row["category"].casefold() == "world"), size // 2 + 1)
    take(rows, size)

    pending = [row for row in rows if row["id"] in selected]
    result, last = [], None
    while pending:
        remaining = len(pending) - 1
        for index, row in enumerate(pending):
            publisher = row["_publisher"]
            if publisher == last:
                continue
            # Leave enough other publishers to separate every remaining occurrence.
            if any(n - (key == publisher) > (remaining + (key != publisher)) // 2 for key, n in usage.items()):
                continue
            usage[publisher] -= 1
            last = publisher
            result.append(pending.pop(index))
            break
        else:
            raise AssertionError("publisher balance cannot be scheduled")
    return result


def parse(raw, feed, base=None):
    root = ET.fromstring(raw, parser=ET.XMLParser(target=NoDtd()))
    family = tag(root)
    if family == "rss":
        channel = next((node for node in root if tag(node) == "channel"), None)
        if channel is None:
            raise ValueError("RSS channel missing")
        entries = [node for node in channel if tag(node) == "item"]
    elif family in ("feed", "rdf"):
        entries = [node for node in root if tag(node) == ("entry" if family == "feed" else "item")]
    else:
        raise ValueError("unsupported feed")

    rows = []
    for entry in entries:
        title = clean(content(entry, ("title",)), 160)
        if not title:
            continue
        link = next((node.get("href") or node.text for node in entry
                     if tag(node) == "link" and node.get("rel", "alternate") == "alternate"
                     and (node.get("href") or node.text)), "")
        guid = content(entry, ("guid", "id")).strip()
        if not link and guid.startswith(("http://", "https://")):
            link = guid
        if not link:
            continue
        try:
            xml_base = "{http://www.w3.org/XML/1998/namespace}base"
            entry_base = urljoin(urljoin(base or feed.url, root.get(xml_base, "")), entry.get(xml_base, ""))
            url, canonical = article_url(link.strip(), entry_base)
        except ValueError:
            continue
        summary = clean(content(entry, ("description", "summary", "encoded", "content")), 180)
        ident = digest(feed.id + ":" + guid) if guid and len(guid) <= 1024 else digest(canonical)
        date_value = content(entry, ("pubdate", "published", "date", "updated")).strip()
        row = dict(id=ident, title=title, source=feed.name, category=feed.category,
                   language=feed.language, publishedAt=published(date_value), summary=summary, url=url)
        day = publication_day(date_value)
        if not day and feed.url == NATURE_RSS and row["publishedAt"] is None:
            day = nature_publication_day(summary)
        if day:
            row["_publicationDay"] = day
        rows.append(row)
    if entries and not rows:
        raise ValueError("no valid entries in nonempty feed")
    return sorted_unique(rows, MAX_ITEMS)


class HttpsRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url_parts(newurl, ("https",))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def response(feed, old, opener):
    headers = {"User-Agent": "Nivea-Bridge/0.1.10 (RSS reader)", "Accept-Encoding": "identity"}
    for key, name in (("etag", "If-None-Match"), ("modified", "If-Modified-Since")):
        if old.get(key):
            headers[name] = old[key]
    deadline = time.monotonic() + TIMEOUT
    try:
        with opener.open(Request(feed.url, headers=headers), timeout=6) as received:
            if received.status != 200:
                raise HTTPError(received.geturl(), received.status, "unexpected RSS status", received.headers, None)
            chunks = bytearray()
            while time.monotonic() < deadline:
                chunk = received.read1(min(65536, MAX_FEED + 1 - len(chunks)))
                if not chunk:
                    payload = bytes(chunks)
                    prefix = payload[:16384].removeprefix(b"\xef\xbb\xbf").lstrip()
                    if HTML_START.match(prefix) and CHALLENGE_TITLE.search(prefix):
                        raise ClientChallenge("RSS endpoint returned a challenge page")
                    return (parse(payload, feed, received.geturl()),
                            received.headers.get("ETag"), received.headers.get("Last-Modified"))
                chunks.extend(chunk)
                if len(chunks) > MAX_FEED:
                    raise ValueError("feed too large")
            raise TimeoutError
    except HTTPError as error:
        with error:
            if error.code == 304 and old.get("updatedAt") and (old.get("etag") or old.get("modified")):
                return None
            raise


def fetch_error(error):
    if isinstance(error, ClientChallenge):
        return "client_challenge"
    if isinstance(error, HTTPError):
        return f"http_{error.code}"
    if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
        return "timeout"
    if isinstance(error, (OSError, HTTPException)):
        return "transport"
    return "invalid_feed"


def current_view(snapshot, clock):
    max_age = snapshot["staleAfterSeconds"]
    sources = snapshot["sources"]
    recent = sum(-120 <= (clock - validated).total_seconds() < max_age for source in sources
                 if (validated := instant(source.get("lastValidatedAt"))) is not None)
    has_data = snapshot["updatedAt"] is not None
    state = snapshot["state"]
    using_cache = snapshot["usingCache"]
    if state == "unconfigured":
        freshness = "no_data"
    elif not recent:
        freshness = "stale" if has_data else "no_data"
        using_cache |= has_data
    elif state == "partial_failure":
        freshness = "partial_failure"
    elif using_cache or state in ("failed", "pending", "config_error"):
        freshness = "cached"
    elif recent < len(sources):
        freshness = "partial_failure"
    else:
        freshness = "live"
    return dict(snapshot, freshness=freshness, usingCache=using_cache)


def envelope(state="unconfigured", sources=(), items=(), checked_at=None, updated_at=None,
             using_cache=False, cache_write_failed=False, refresh_minutes=DEFAULT_REFRESH_MINUTES):
    sources = list(sources)
    attempted = max((s["lastAttemptAt"] for s in sources if s.get("lastAttemptAt")), default=None)
    validated = max((s["lastValidatedAt"] for s in sources if s.get("lastValidatedAt")), default=None)
    # Reserve capacity for the longest freshness label before selecting the HTTP view.
    result = dict(type="news.rss", schemaVersion=1, state=state, checkedAt=checked_at,
                  updatedAt=updated_at, lastAttemptAt=attempted, lastValidatedAt=validated,
                  freshness="partial_failure", staleAfterSeconds=refresh_minutes * 120,
                  usingCache=using_cache, cacheWriteFailed=cache_write_failed,
                  truncated=False, sources=sources, items=list(items))
    while len(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()) > MAX_WIRE:
        result["items"].pop()
        result["truncated"] = True
    return current_view(result, utc_now())


def source_status(feed, record, state, error=None, checked=None):
    return dict(id=feed.id, name=feed.name, language=feed.language, category=feed.category, state=state,
                error=error, checkedAt=checked, updatedAt=record.get("updatedAt"),
                lastAttemptAt=record.get("lastAttemptAt"), lastValidatedAt=record.get("lastValidatedAt"),
                itemCount=len(record.get("items", [])))


class Collector:
    def __init__(self, cache, opener=None):
        self.cache = cache
        self.opener = opener or build_opener(HttpsRedirect())
        self.records = {}
        self.cache_failed = False
        try:
            with cache.open("rb") as stream:
                raw = stream.read(MAX_CACHE + 1)
            if len(raw) <= MAX_CACHE:
                stored = json.loads(raw)
                if isinstance(stored, dict) and stored.get("version") == 1 and isinstance(stored.get("feeds"), dict):
                    self.records = stored["feeds"]
        except (OSError, ValueError, RecursionError):
            pass

    def scoped(self, feeds):
        result = {}
        for feed in feeds:
            record = self.records.get(feed.id)
            if (not isinstance(record, dict) or record.get("url") != feed.url or
                    not isinstance(record.get("items"), list)):
                continue
            updated_at = record.get("updatedAt")
            if (updated_at is not None and instant(updated_at) is None) or (updated_at is None and record["items"]):
                continue
            rows = record["items"][:MAX_ITEMS]
            try:
                for row in rows:
                    if (not isinstance(row, dict) or
                        any(not isinstance(row.get(k), str) or len(row[k]) > n for k, n in
                            (("id", 32), ("title", 160), ("summary", 180), ("url", 1024))) or
                        (row.get("publishedAt") is not None and not isinstance(row["publishedAt"], str))):
                        raise ValueError("invalid cache item")
                    article_url(row["url"], "")
                safe = []
                for r in rows:
                    row = dict(id=r["id"], title=r["title"], summary=r["summary"], url=r["url"], publishedAt=r.get("publishedAt"),
                               source=feed.name, language=feed.language, category=feed.category)
                    day = publication_day(r.get("_publicationDay"))
                    if feed.url == NATURE_RSS and "_publicationDay" not in r and row["publishedAt"] is None:
                        day = nature_publication_day(row["summary"])
                    if day and row["publishedAt"] is None:
                        row["_publicationDay"] = day
                    safe.append(row)
                validators = {k: record[k] if updated_at and isinstance(record.get(k), str) else None
                              for k in ("etag", "modified")}
                attempted = instant(record.get("lastAttemptAt"))
                validated = instant(record.get("lastValidatedAt")) if updated_at else None
                result[feed.id] = dict(url=feed.url, items=safe, updatedAt=updated_at,
                                       lastAttemptAt=stamp(attempted) if attempted else None,
                                       lastValidatedAt=stamp(validated) if validated else None, **validators)
            except ValueError:
                continue
        return result

    def persist(self, before):
        if before == self.records and not self.cache_failed:
            return
        try:
            temporary = self.cache.with_suffix(".tmp")
            temporary.write_text(json.dumps(dict(version=1, feeds=self.records), ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, self.cache)
            self.cache_failed = False
        except OSError:
            self.cache_failed = True

    def project(self, state, status, feeds, limit, balance_publishers, refresh_minutes, checked=None, using_cache=False):
        updated = max((x["updatedAt"] for x in self.records.values() if x["updatedAt"] is not None), default=None)
        publishers = {feed.id: feed.publisher or feed.id for feed in feeds}
        available = sorted_unique((dict(row, _publisher=publishers[ident])
                                   for ident, rec in self.records.items() for row in rec["items"]),
                                  MAX_SOURCES * MAX_ITEMS if balance_publishers else limit)
        truncated = False
        while True:
            selected = balanced_items(available, limit) if balance_publishers else available
            view_state = "empty" if not selected and state in ("ready", "unchanged") else state
            result = envelope(view_state, status, public_items(selected), checked, updated,
                              using_cache, self.cache_failed, refresh_minutes)
            if not balance_publishers or not result["truncated"]:
                result["truncated"] |= truncated
                return result
            limit, truncated = len(result["items"]), True

    def collect(self, feeds, limit, publish=lambda value: None, *, balance_publishers=False,
                refresh_minutes=DEFAULT_REFRESH_MINUTES):
        before = self.records
        self.records = self.scoped(feeds)
        if not feeds:
            self.persist(before)
            return envelope(cache_write_failed=self.cache_failed, refresh_minutes=refresh_minutes)
        pending = [source_status(feed, self.records.get(feed.id, {}), "pending") for feed in feeds]
        publish(self.project("pending", pending, feeds, limit, balance_publishers, refresh_minutes,
                             using_cache=any(rec["updatedAt"] for rec in self.records.values())))
        checks = []
        failures = 0
        changed = False
        from_cache = False
        for feed in feeds:
            old = self.records.get(feed.id, dict(url=feed.url, items=[], updatedAt=None,
                                                   lastValidatedAt=None, etag=None, modified=None))
            current = dict(old, lastAttemptAt=stamp())
            state, error = "unchanged", None
            try:
                received = response(feed, old, self.opener)
            except (OSError, HTTPException, ValueError, ET.ParseError, RecursionError) as exc:
                failures += 1
                had_data = old["updatedAt"] is not None
                from_cache |= had_data
                state = "cached" if had_data else "failed"
                error = fetch_error(exc)
            else:
                current["lastValidatedAt"] = stamp()
                if received is not None:
                    rows, etag, modified = received
                    # An internal date backfill can change the order without changing an article.
                    updated = (old["updatedAt"] is None or
                               {row["id"]: row for row in public_items(rows)} !=
                               {row["id"]: row for row in public_items(old["items"])})
                    changed |= updated
                    state = ("ready" if rows else "empty") if updated else "unchanged"
                    current.update(items=rows, etag=etag, modified=modified,
                                   updatedAt=current["lastValidatedAt"] if updated else old["updatedAt"])
            self.records[feed.id] = current
            checks.append(source_status(feed, current, state, error, stamp()))
        self.persist(before)
        if failures:
            state = "failed" if failures == len(feeds) else "partial_failure"
        elif not any(rec["items"] for rec in self.records.values()):
            state = "empty"
        else:
            state = "ready" if changed else "unchanged"
        return self.project(state, checks, feeds, limit, balance_publishers, refresh_minutes, stamp(), from_cache)


def run(store, stop, path):
    collector = Collector(path.with_name("news-cache.json"))
    last = None
    due = 0
    active = False

    def publish(value):
        with store.lock:
            store.news = value

    while not stop.is_set():
        try:
            settings = config(path)
        except (OSError, ValueError, RecursionError):
            if active:
                with store.lock:
                    store.news = dict(store.news, state="config_error", usingCache=bool(store.news["updatedAt"]))
            else:
                publish(envelope("config_error"))
            last = None
        else:
            clock = time.monotonic()
            if settings != last or clock >= due:
                feeds, minutes, limit, balance_publishers = settings
                state = collector.collect(feeds, limit, publish if settings != last else lambda value: None,
                                          balance_publishers=balance_publishers, refresh_minutes=minutes)
                publish(state)
                active = bool(feeds)
                last, due = settings, time.monotonic() + minutes * 60
        stop.wait(15)
