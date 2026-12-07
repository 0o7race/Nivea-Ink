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
    news = ble_publisher.news_source.envelope()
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
        ble_publisher.run(Store(), stop, lambda: datetime.now(timezone.utc), lambda d, n: None,
                          transport_factory=lambda: tx, interval=1)
        self.assertTrue(tx.closed)
        kinds=[p['type'] for p in tx.sent]
        self.assertIn('nivea.calendar.range', kinds)
        self.assertIn('nivea.calendar.snapshot', kinds)
        self.assertIn('codex.quota', kinds)
        self.assertIn('news.rss', kinds)
        self.assertEqual(next(p for p in tx.sent if p['type']=='nivea.calendar.range')['payload']['day'], 20001)

    def test_failed_calendar_read_does_not_block_regular_snapshots(self):
        tx = Transport()
        with patch.object(tx, 'read_calendar_request', side_effect=RuntimeError('unavailable')):
            with self.assertLogs(ble_publisher.log, level='WARNING'):
                ble_publisher.run(
                    Store(), Stop(), lambda: datetime.now(timezone.utc), lambda d, n: None,
                    transport_factory=lambda: tx, interval=1,
                )
        self.assertIn('codex.quota', [packet['type'] for packet in tx.sent])
        self.assertTrue(tx.closed)


if __name__ == '__main__':
    unittest.main()
