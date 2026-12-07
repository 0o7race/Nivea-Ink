import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from threading import RLock
import ble_publisher

class Stop:
    def __init__(self): self.done = False
    def is_set(self): return self.done
    def wait(self, interval): self.done = True

class Store:
    lock = RLock()
    mode = 'live'
    diagnostic = {}
    calendar_range = ('unconfigured', '0' * 32, None, ())
    news = {'type': 'news.rss'}
    def snapshot(self):
        return {'mode':'live', 'calendarNext':None, 'errors':{}, 'modules': {
            'calendar.today': {'snapshot': {'type':'calendar.today'}, 'status':'live'},
            'codex.quota': {'snapshot': {'type':'codex.quota'}, 'status':'live'}}}

class Transport:
    def __init__(self): self.is_connected = False; self.sent = []; self.closed = False
    def connect(self): self.is_connected = True
    def read_calendar_request(self): return {'first': 20000, 'day':20001, 'offset':0}
    def send(self, p): self.sent.append(p)
    def close(self): self.closed = True

class PublisherTest(unittest.TestCase):
    def test_sends_range_and_existing_snapshots_and_closes(self):
        tx=Transport(); stop=Stop()
        with patch.object(ble_publisher.news_source, 'current_view', side_effect=lambda news, now: news):
            ble_publisher.run(Store(), stop, lambda: datetime.now(timezone.utc), lambda d, n: None,
                              transport_factory=lambda:tx, interval=1)
        self.assertTrue(tx.closed)
        kinds=[p['type'] for p in tx.sent]
        self.assertIn('nivea.calendar.range', kinds)
        self.assertIn('nivea.calendar.snapshot', kinds)
        self.assertIn('codex.quota', kinds)
        self.assertIn('news.rss', kinds)
        self.assertEqual(next(p for p in tx.sent if p['type']=='nivea.calendar.range')['payload']['day'], 20001)

if __name__ == '__main__': unittest.main()
