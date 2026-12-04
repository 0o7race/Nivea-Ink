"""Probe configured public publishers. Report only result classes and a short public sample."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import urllib.request
import bridge  # Initialize the same Windows TLS trust as the service.
import news_source as news

parser = argparse.ArgumentParser()
parser.add_argument("config", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
feeds, _, _, _ = news.config(args.config)

def check(feed):
    history = []
    opener = urllib.request.build_opener(news.HttpsRedirect())
    for _ in range(2):
        try:
            items, etag, modified = news.response(feed, {}, opener)
            return feed.id, dict(state="ready" if items else "empty", items=len(items),
                                 timestamps=sum(bool(row["publishedAt"]) for row in items),
                                 datesOnly=sum("_publicationDay" in row for row in items),
                                 titles=sum(bool(row["title"]) for row in items),
                                 linkHosts=sorted({news.urlsplit(row["url"]).hostname for row in items}),
                                 etag=bool(etag), modified=bool(modified), retryErrors=history), items
        except Exception as error:
            history.append(f"http_{error.code}" if hasattr(error,"code") else type(error).__name__)
    return feed.id, dict(state="failed", retryErrors=history), []

with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(check, feeds))
checked = news.stamp()
statuses = {ident: status for ident, status, _ in results}
(args.out / "live-feeds.json").write_text(json.dumps(dict(checkedAt=checked, feeds=statuses),
                                               ensure_ascii=False, indent=2), encoding="utf8")
# Keep one item per successful publisher in the artifact and omit publisher excerpts here.
sample = [dict(rows[0], summary="") for _, _, rows in results if rows]
assert sample
summary = {"sampledAt": checked, "sourceCount": len(sample),
           "items": news.public_items(news.sorted_unique(sample, len(feeds)))}
(args.out / "NEWS-live-sample.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf8")
for ident, status in statuses.items():
    print(ident, status["state"], status.get("items",0), status.get("retryErrors",[]))
