import io
import json
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET

import bridge
import migrate_news
import news_source as news
from test_m5 import loopback, wire


AI = news.Feed("ai", "Source A", "https://publisher.test/feed", "en", "AI")
SCI = news.Feed("sci", "Source B", "https://other.test/feed", "en", "Science")


def rss(*items):
    return ("<rss version='2.0'><channel><title>Test</title>" + "".join(items) + "</channel></rss>").encode()


def item(title="Main article", link="https://publisher.test/a", stamp="Tue, 01 Dec 2026 12:30:00 GMT",
         guid="entry-1", summary="Clean content"):
    return (f"<item><title>{title}</title><link>{link}</link><guid>{guid}</guid>"
            f"<pubDate>{stamp}</pubDate><description><![CDATA[{summary}]]></description></item>")


class Response(io.BytesIO):
    status = 200
    headers = {"ETag": '"fixture"', "Last-Modified": "Tue, 01 Dec 2026 12:00:00 GMT"}
    def geturl(self):
        return "https://publisher.test/feed"


class Opener:
    def __init__(self, *replies):
        self.calls = []
        self.replies = iter(replies)

    def open(self, request, timeout):
        self.calls.append((request, timeout))
        response = next(self.replies)
        if isinstance(response, int):
            raise HTTPError(request.full_url, response, "", {}, io.BytesIO())
        if isinstance(response, Exception):
            raise response
        return Response(response)


class NewsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cache = self.root / "news-cache.json"

    def test_rss_normalizes_fields_and_html(self):
        records = news.parse(rss(item(summary="<p>First</p><script>hidden()</script><p>A &amp; B</p>")), AI)
        row, = records
        self.assertEqual(row["publishedAt"], "2026-12-01T12:30:00Z")
        self.assertEqual(row["summary"], "First A & B")
        self.assertEqual((row["source"],row["category"],row["language"]), ("Source A","AI","en"))
        self.assertEqual(len(row["id"]),32)

    def test_atom_and_rdf(self):
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom" xml:base="https://publisher.test/"><entry>
          <id>tag:example.org,2026:a</id><title>Item</title><link rel="alternate" href="/a"/>
          <published>2026-12-02T01:00:00+08:00</published><summary>Short</summary></entry></feed>"""
        row, = news.parse(atom, SCI)
        self.assertEqual((row["url"],row["publishedAt"],row["category"]),
                         ("https://publisher.test/a","2026-12-01T17:00:00Z","Science"))
        rdf = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
          xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/">
          <item><title>RDF item</title><link>https://other.test/a</link><dc:date>2026-12-01T10:00:00Z</dc:date></item></rdf:RDF>"""
        self.assertEqual(news.parse(rdf, SCI)[0]["publishedAt"],"2026-12-01T10:00:00Z")

    def test_missing_fields_and_unsafe_links(self):
        valid = item(stamp="", guid="", summary="")
        rows = news.parse(rss(item(title=""), item(title="Unsafe", link="javascript:alert(1)"), valid), AI)
        row, = rows
        self.assertIsNone(row["publishedAt"])
        self.assertEqual(row["summary"], "")
        self.assertEqual(news.parse(rss(valid),AI)[0]["id"],row["id"])
        self.assertEqual(news.parse(rss('<item><title>Link fallback</title><guid>https://publisher.test/fallback</guid></item>'),AI)[0]['url'],
                         'https://publisher.test/fallback')

    def test_dedup_and_order(self):
        newest = item("Newer", "https://publisher.test/a?utm_campaign=x#top",
                      "Wed, 02 Dec 2026 10:00:00 GMT", "revised")
        older = item("Older", "http://publisher.test/a", guid="from-other-source")
        same_guid = item("Old revision", "https://publisher.test/previous", guid="revised")
        distinct = item("Unique", "https://publisher.test/b", stamp="", guid="other")
        rows = news.parse(rss(same_guid, newest, distinct), AI) + news.parse(rss(older), SCI)
        result = news.sorted_unique(rows,20)
        self.assertEqual([r["title"] for r in result],["Newer","Unique"])
        self.assertEqual(result[0]["url"],"https://publisher.test/a")

    def test_bbc_deduplicates_domains_and_rss_campaign_parameters(self):
        rows = news.parse(rss(item(link="https://www.bbc.co.uk/news/articles/a?at_medium=RSS")), AI)
        rows += news.parse(rss(item(link="https://www.bbc.com/news/articles/a?at_campaign=rss")), SCI)
        self.assertEqual(len(news.sorted_unique(rows, 20)), 1)
        self.assertEqual(news.parse(rss(item(link="https://publisher.test/a?at_medium=important")), AI)[0]["url"],
                         "https://publisher.test/a?at_medium=important")

    def test_date_only_uses_publication_day_for_order_and_survives_cache(self):
        raw = rss(item("Yesterday", "https://publisher.test/a", "2026-12-03", "a"),
                  item("Today", "https://publisher.test/b", "2026-12-04", "b"))
        live = news.Collector(self.cache, Opener(raw)).collect((AI,), 20)
        cached = news.Collector(self.cache, Opener(503)).collect((AI,), 20)
        self.assertEqual([row["title"] for row in live["items"]], ["Today", "Yesterday"])
        self.assertTrue(all(row["publishedAt"] is None and "_publicationDay" not in row for row in live["items"]))
        self.assertEqual(cached["items"], live["items"])

    def test_curated_publishers_use_actual_total_and_preserve_diversity_offline(self):
        bbc = news.Feed("bbc", "BBC World", "https://bbc.test/world", "en", "World", "bbc")
        bbc_tech = news.Feed("bbc-tech", "BBC Technology", "https://bbc.test/tech", "en", "Technology", "bbc")
        world = news.Feed("world", "Other World", "https://world.test/rss", "en", "World", "world")
        science = news.Feed("journal", "Journal", "https://journal.test/rss", "en", "Science", "journal")
        f = (bbc, bbc_tech, world, science)

        def articles(feed, count):
            return rss(*(item(f"{feed.id}-{i}", f"{feed.url}/{i}", guid=str(i)) for i in range(count)))

        client = news.Collector(self.cache, Opener(*(articles(feed, n) for feed, n in zip(f, (18, 5, 5, 3)))))
        view = client.collect(f, 20, balance_publishers=True)
        entries = view["items"]
        self.assertEqual(len(entries), 13)
        publishers = ["BBC" if row["source"].startswith("BBC") else row["source"] for row in entries]
        self.assertTrue(all(count * 5 <= len(entries) * 2 for count in Counter(publishers).values()))
        self.assertTrue(all(a != b for a, b in zip(publishers, publishers[1:])))
        self.assertGreater(sum(row["category"] == "World" for row in entries), len(entries) / 2)
        self.assertTrue({"Technology", "Science"} <= {row["category"] for row in entries})

        replay = news.Collector(self.cache, Opener(503, 503, 503, 503)).collect(f, 20, balance_publishers=True)
        self.assertTrue(replay["usingCache"])
        self.assertEqual((replay["items"], replay["updatedAt"]), (entries, view["updatedAt"]))

    def test_curated_does_not_fill_with_one_or_two_publishers(self):
        opener = Opener(rss(item()), rss(item(link="https://other.test/b")))
        view = news.Collector(self.cache, opener).collect((AI, SCI), 20, balance_publishers=True)
        self.assertEqual((view["state"], view["items"]), ("empty", []))
        self.assertEqual([source["itemCount"] for source in view["sources"]], [1, 1])

    def test_wire_budget_recomputes_publisher_share_on_final_items(self):
        feeds = tuple(news.Feed(name, name, f"https://{name}.test/rss", "en", "World")
                      for name in ("brief", "desk", "journal"))
        content = [rss(*(item("界" * 150 + str(i), f"{feed.url}/" + "界" * 950 + str(i),
                              guid=str(i), summary="界" * 180) for i in range(9))) for feed in feeds]
        view = news.Collector(self.cache, Opener(*content)).collect(feeds, 20, balance_publishers=True)
        items = view["items"]
        self.assertTrue(view["truncated"])
        self.assertTrue(items)
        self.assertLessEqual(len(json.dumps(view, ensure_ascii=False, separators=(",", ":")).encode()), news.MAX_WIRE)
        self.assertTrue(all(n * 5 <= len(items) * 2 for n in Counter(row["source"] for row in items).values()))

    def test_default_lineup_and_migration_backup(self):
        path = self.root / "news.json"
        previous = b'{"feeds":[],"refreshMinutes":60,"maxItems":12}\r\n'
        path.write_bytes(previous)
        self.cache.write_bytes(b'{"version":1,"feeds":{}}')
        backup = migrate_news.migrate(path)
        self.assertEqual((backup / path.name).read_bytes(), previous)
        self.assertEqual((backup / self.cache.name).read_bytes(), self.cache.read_bytes())
        feeds, minutes, limit, balance = news.config(path)
        self.assertEqual([f.name for f in feeds], ["BBC World", "BBC 中文", "BBC Technology", "The Guardian World",
                                                 "Associated Press", "Nature"])
        self.assertEqual([f.language for f in feeds].count("zh-CN"), 1)
        self.assertEqual([f.publisher for f in feeds[:3]], ["bbc"] * 3)
        self.assertEqual((minutes, limit, balance), (60, 12, True))
        self.assertIsNone(migrate_news.migrate(path))
        self.assertEqual((backup / path.name).read_bytes(), previous)

    def test_migration_write_failure_keeps_existing_config(self):
        path = self.root / "news.json"
        original = b'{"feeds":[]}'
        path.write_bytes(original)
        with patch.object(migrate_news.os, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                migrate_news.migrate(path)
        self.assertEqual(path.read_bytes(), original)
        backup, = self.root.glob("news-m85-backup-*")
        self.assertEqual((backup / path.name).read_bytes(), original)

    def test_limits(self):
        rows = news.parse(rss(*(item(f"{i} " + "a"*400, f"https://publisher.test/{i}", guid=str(i), summary="b"*500) for i in range(30))), AI)
        self.assertEqual(len(rows),20)
        self.assertTrue(all(len(r["title"])==160 and len(r["summary"])==180 for r in rows))
        self.assertEqual(len(news.sorted_unique(rows,10)),10)
        big = [dict(row, url="https://publisher.test/" + "界" * 990,
                    summary="界"*180, title="界"*160) for row in rows]
        bounded = news.envelope("ready",items=big)
        self.assertTrue(bounded["truncated"])
        self.assertLessEqual(len(json.dumps(bounded,ensure_ascii=False,separators=(",",":")).encode()),news.MAX_WIRE)

    def test_empty_feed(self):
        client = news.Collector(self.cache,Opener(rss(),rss()))
        self.assertEqual(client.collect((AI,),20)["state"],"empty")
        self.assertEqual(client.collect((AI,),20)["items"],[])

    def test_invalid_xml_and_dtd(self):
        with self.assertRaises(ET.ParseError):
            news.parse(b"<rss>",AI)
        with self.assertRaises(ValueError):
            news.parse(b'<!DOCTYPE rss SYSTEM "https://publisher.test/external"><rss/>',AI)
        with self.assertRaises(ValueError):
            news.parse(rss(item(title="")),AI)

    def test_partial_failure_and_recovery(self):
        opener = Opener(rss(item()), URLError("fixture"), 304,
                        rss(item("Science report","https://other.test/a")))
        client = news.Collector(self.cache,opener)
        first = client.collect((AI,SCI),20)
        self.assertEqual(first["state"],"partial_failure")
        self.assertEqual([x["error"] for x in first["sources"]],[None,"transport"])
        second = client.collect((AI,SCI),20)
        self.assertEqual(second["state"],"ready")
        self.assertEqual({r["category"] for r in second["items"]},{"AI","Science"})
        self.assertEqual(opener.calls[2][0].get_header("If-none-match"), '"fixture"')

    def test_network_failure_preserves_disk_cache(self):
        client = news.Collector(self.cache,Opener(rss(item())))
        first = client.collect((AI,),20)
        before = json.loads(self.cache.read_bytes())["feeds"][AI.id]
        restarted = news.Collector(self.cache,Opener(503,TimeoutError()))
        for error in ("http_503","timeout"):
            snapshot = restarted.collect((AI,),20)
            self.assertEqual(snapshot["state"],"failed")
            self.assertTrue(snapshot["usingCache"])
            self.assertEqual(snapshot["items"],first["items"])
            self.assertEqual(snapshot["updatedAt"],first["updatedAt"])
            self.assertEqual(snapshot["sources"][0]["error"],error)
            now = json.loads(self.cache.read_bytes())["feeds"][AI.id]
            self.assertEqual({k: v for k, v in now.items() if k != "lastAttemptAt"},
                             {k: v for k, v in before.items() if k != "lastAttemptAt"})

    def test_unchanged_validators_and_atomic_failure(self):
        client = news.Collector(self.cache,Opener(rss(item()),304,rss(item("New","https://publisher.test/b"))))
        before = client.collect((AI,),20)
        same = client.collect((AI,),20)
        self.assertEqual(same["state"],"unchanged")
        self.assertEqual(same["updatedAt"],before["updatedAt"])
        old_bytes = self.cache.read_bytes()
        with patch.object(news.os,"replace",side_effect=OSError):
            changed = client.collect((AI,),20)
        self.assertTrue(changed["cacheWriteFailed"])
        self.assertEqual(changed["items"][0]["title"],"New")
        self.assertEqual(self.cache.read_bytes(),old_bytes)

    def test_config_and_source_identity(self):
        path = self.root / "news.json"
        self.assertEqual(news.config(path),((),45,20,False))
        path.write_text('{"feeds":[{"id":"broken","url":"http://publisher.test"}]}',encoding="utf8")
        with self.assertRaises(ValueError):
            news.config(path)

        class Stop:
            finished = False
            def is_set(self):
                return self.finished
            def wait(self, _delay):
                self.finished = True

        store = bridge.Store()
        news.run(store,Stop(),path)
        self.assertEqual(store.news["state"],"config_error")
        client = news.Collector(self.cache,Opener(rss(item()),503))
        client.collect((AI,),20)
        switched = client.collect((news.Feed(AI.id, AI.name,"https://publisher.test/newfeed","en","AI"),),20)
        self.assertFalse(switched["usingCache"])
        self.assertFalse(switched["items"])
        self.assertEqual(client.collect((),20)["state"],"unconfigured")

    def test_bearer_http_and_protocol_isolation(self):
        store = bridge.Store()
        with loopback(store) as (addr,key):
            self.assertIn(b"401", wire(addr,"invalid","news/rss").splitlines()[0])
            start = json.loads(wire(addr,key,"news/rss").split(b"\r\n\r\n",1)[1])
            self.assertEqual(start["state"],"unconfigured")
            store.news = news.Collector(self.cache,Opener(rss(item()))).collect((AI,),20)
            result = json.loads(wire(addr,key,"news/rss").split(b"\r\n\r\n",1)[1])
            self.assertEqual(result,store.news)
            snapshot = json.loads(wire(addr,key,"snapshot").split(b"\r\n\r\n",1)[1])
            self.assertNotIn("news.rss",snapshot["modules"])
            self.assertIn("codex.feed",snapshot["modules"])
