import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import bridge
import news_source as news
from test_m5 import loopback, wire
from test_news import AI, Opener, Response, item, rss


NATURE = news.Feed("nature", "Nature", "https://www.nature.com/nature.rss", "en", "Science", "nature")
CHALLENGE = b'<!DOCTYPE html><html><head><title>Client Challenge</title></head><body>JavaScript required</body></html>'
STAMP = dt.datetime(2026, 12, 4, 8, 0, tzinfo=dt.timezone.utc)


def dated_item(title, date, ident, summary=""):
    return item(title, f"https://www.nature.com/articles/{ident}", date, ident, summary)


class NewsReliabilityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / "news-cache.json"
        self.clock = STAMP

    def collect(self, collector, feeds=(NATURE,), *, refresh_minutes=45):
        with patch.object(news, "utc_now", side_effect=lambda: self.clock, create=True):
            return collector.collect(feeds, 20, refresh_minutes=refresh_minutes)

    def advance(self, minutes):
        self.clock += dt.timedelta(minutes=minutes)

    def old_cache(self, payload):
        stored = news.parse(payload, NATURE)
        for row in stored:
            if row["summary"].startswith(("Published online:", "Nature, Published online:")):
                row.pop("_publicationDay", None)
        record = dict(url=NATURE.url, items=stored, etag='"fixture"', modified=None,
                      updatedAt=news.stamp(STAMP))
        self.cache.write_text(json.dumps({"version": 1, "feeds": {"nature": record}}), encoding="utf-8")
        return record

    def test_challenge_is_distinct_and_isolated_before_recovery(self):
        feeds = (NATURE,) + tuple(news.Feed(f"s{i}", f"Source {i}", f"https://source{i}.test/rss", "en", "World")
                                  for i in range(5))
        local = [rss(item(f"Source {i} headline", f.url + "/story")) for i, f in enumerate(feeds[1:])]
        original = rss(dated_item("Old Nature", "2026-12-03", "old"))
        recovered = rss(dated_item("New Nature", "2026-12-04", "new"))
        collector = news.Collector(self.cache, Opener(original, *local, CHALLENGE, *local, recovered, *local))
        first = self.collect(collector, feeds)
        self.advance(45)
        failure = self.collect(collector, feeds)
        source, *other = failure["sources"]
        self.assertEqual((failure["state"], failure["freshness"]), ("partial_failure", "partial_failure"))
        self.assertEqual((source["state"], source["error"]), ("cached", "client_challenge"))
        for field in ("lastValidatedAt", "updatedAt"):
            self.assertEqual(source[field], first["sources"][0][field])
        self.assertEqual(source["lastAttemptAt"], news.stamp(self.clock))
        self.assertEqual(failure["items"], first["items"])
        self.assertTrue(all(s["state"] == "unchanged" and s["error"] is None for s in other))
        self.assertTrue(all(s["lastValidatedAt"] == news.stamp(self.clock) for s in other))
        self.advance(45)
        ready = self.collect(collector, feeds)
        self.assertEqual((ready["freshness"], ready["sources"][0]["updatedAt"]), ("live", news.stamp(self.clock)))
        self.assertTrue(any(row["title"] == "New Nature" for row in ready["items"]))

    def test_validations_advance_only_on_200_valid_or_304(self):
        good = rss(dated_item("Nature", "2026-12-04", "n"))
        collector = news.Collector(self.cache, Opener(good, good, 304))
        first = self.collect(collector)
        for _ in range(2):
            self.advance(45)
            later = self.collect(collector)
            self.assertEqual(later["lastValidatedAt"], news.stamp(self.clock))
            self.assertEqual(later["updatedAt"], first["updatedAt"])
        collector = news.Collector(self.cache, Opener(CHALLENGE, b"<rss>", TimeoutError()))
        for error, freshness in (("client_challenge", "cached"), ("invalid_feed", "stale"), ("timeout", "stale")):
            self.advance(45)
            failed = self.collect(collector)
            self.assertEqual(failed["lastAttemptAt"], news.stamp(self.clock))
            self.assertEqual(failed["lastValidatedAt"], later["lastValidatedAt"])
            self.assertEqual(failed["sources"][0]["error"], error)
            self.assertEqual(failed["freshness"], freshness)
            self.assertEqual(failed["updatedAt"], first["updatedAt"])

    def test_unsolicited_304_does_not_validate_a_cold_source(self):
        view = self.collect(news.Collector(self.cache, Opener(304)))
        self.assertEqual(view["freshness"], "no_data")
        self.assertIsNone(view["lastValidatedAt"])
        self.assertEqual(view["sources"][0]["error"], "http_304")

    def test_incomplete_http_response_does_not_validate_even_with_parseable_xml(self):
        response = Response(rss(item()))
        response.status = 206
        opener = Mock()
        opener.open.return_value = response
        view = self.collect(news.Collector(self.cache, opener))
        self.assertIsNone(view["lastValidatedAt"])
        self.assertEqual(view["sources"][0]["error"], "http_206")

    def test_migration_keeps_original_fields_and_is_idempotent(self):
        record = self.old_cache(rss(dated_item("Legacy Nature", "", "abc", "Nature, Published online: 04 December 2026; DOI"),
                                    dated_item("Invalid date", "", "def", "Published online: 31 February 2026."),
                                    dated_item("Unstructured", "", "ghi", "A report Published online: 04 December 2026.")))
        collector = news.Collector(self.cache, Opener(304, 304))
        first = self.collect(collector)
        migrated = self.cache.read_bytes()
        second = self.collect(collector)
        self.assertEqual(self.cache.read_bytes(), migrated)
        self.assertEqual(first, second)
        self.assertEqual(first["updatedAt"], record["updatedAt"])
        internal = json.loads(migrated)["feeds"][NATURE.id]["items"]
        for original, enriched in zip(record["items"], internal):
            self.assertEqual(original, {k: v for k, v in enriched.items() if k != "_publicationDay"})
            self.assertEqual(enriched.get("_publicationDay"), "2026-12-04" if original["title"] == "Legacy Nature" else None)
        self.assertTrue(all(row["publishedAt"] is None and "_publicationDay" not in row for row in first["items"]))
        self.assertEqual(first["items"][0]["title"], "Legacy Nature")

    def test_legacy_and_structured_nature_dates_sort_without_fake_timestamp(self):
        original = self.old_cache(rss(dated_item("Legacy Today", "", "a", "Published online: 04 December 2026"),
                                      dated_item("Structured Yesterday", "2026-12-03", "b"),
                                      dated_item("Unknown", "", "c")))
        result = self.collect(news.Collector(self.cache, Opener(304)))
        self.assertEqual([r["title"] for r in result["items"]], ["Legacy Today", "Structured Yesterday", "Unknown"])
        self.assertEqual(result["updatedAt"], original["updatedAt"])

    def test_reordered_legacy_records_and_metadata_only_refresh_keep_content_timestamp(self):
        older = dated_item("Older", "", "b", "Nature, Published online: 03 December 2026; DOI")
        newer = dated_item("Newer", "", "a", "Nature, Published online: 04 December 2026; DOI")
        legacy = rss(older, newer)
        original = self.old_cache(legacy)
        payload = rss(older.replace("<pubDate></pubDate>", "<pubDate>2026-12-03</pubDate>"),
                      newer.replace("<pubDate></pubDate>", "<pubDate>2026-12-04</pubDate>"))
        collector = news.Collector(self.cache, Opener(legacy, payload))
        for _ in range(2):
            self.advance(45)
            result = self.collect(collector)
            self.assertEqual(result["state"], "unchanged")
            self.assertEqual(result["lastValidatedAt"], news.stamp(self.clock))
            self.assertEqual(result["updatedAt"], original["updatedAt"])
            self.assertEqual([row["title"] for row in result["items"]], ["Newer", "Older"])

    def test_worker_stop_becomes_stale_at_read_without_changing_snapshot(self):
        store = bridge.Store()
        store.news = self.collect(news.Collector(self.cache, Opener(rss(item()))), (AI,), refresh_minutes=30)
        before = store.news
        with loopback(store) as (addr, key):
            for minutes, expected in ((59, b"live"), (60, b"stale")):
                with patch.object(bridge, "now", return_value=STAMP + dt.timedelta(minutes=minutes)):
                    raw = wire(addr, key, "news/rss")
                headers, body = raw.split(b"\r\n\r\n", 1)
                result = json.loads(body)
                self.assertIn(b"X-Nivea-Status: " + expected, headers)
                self.assertEqual(result["freshness"], expected.decode())
                self.assertEqual(result["state"], "ready")  # Firmware's existing enum is preserved.
                self.assertEqual(result["usingCache"], minutes == 60)
                self.assertEqual(result["checkedAt"], before["checkedAt"])
                self.assertEqual(result["updatedAt"], before["updatedAt"])
        self.assertIs(store.news, before)
        self.assertEqual(store.news["freshness"], "live")
