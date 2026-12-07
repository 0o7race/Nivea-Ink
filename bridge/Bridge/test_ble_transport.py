import asyncio
import json
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import patch
from ble_transport.transport import BleTransport
from ble_transport.protocol import HEADER_STRUCT, SERVICE_UUID

class FakeClient:
    is_connected = True
    mtu_size = 23
    def __init__(self, transport, truncate_ack=False):
        self.transport = transport
        self.truncate_ack = truncate_ack
        self.frames = []
        self.read_count = 0
        self.ack = None
    async def write_gatt_char(self, char, data, response):
        self.frames.append(data)
        magic, msg, index, total, length, crc = HEADER_STRUCT.unpack_from(data)
        if index + 1 == total:
            ack = {'status':'ok', 'msgId':msg, 'len':length, 'crc32':f'{crc:08x}', 'chunks':total}
            self.ack = json.dumps(ack).encode()
            notification = self.ack[:self.mtu_size - 3] if self.truncate_ack else self.ack
            self.transport._on_ack_notification(None, bytearray(notification))

    async def read_gatt_char(self, char):
        self.read_count += 1
        if self.read_count == 1:
            return json.dumps(dict(json.loads(self.ack), msgId=99)).encode()
        return self.ack

class TransportTest(unittest.IsolatedAsyncioTestCase):
    async def test_small_mtu_frames_and_ack(self):
        payload = b'{"type":"test","data":"hello"}'
        tx = BleTransport()
        tx._op_lock = asyncio.Lock()
        tx._tx_lock = asyncio.Lock()
        client = FakeClient(tx)
        tx._client = client
        result = await tx._send_async(payload, 2)
        self.assertEqual(result.length, len(payload))
        self.assertEqual(result.crc32, f'{zlib.crc32(payload):08x}')
        self.assertTrue(all(len(frame) <= 20 for frame in client.frames))
        self.assertEqual(b''.join(frame[HEADER_STRUCT.size:] for frame in client.frames), payload)

    async def test_short_notification_recovers_full_ack_and_ignores_stale_value(self):
        tx = BleTransport()
        tx._op_lock = asyncio.Lock()
        tx._tx_lock = asyncio.Lock()
        client = FakeClient(tx, truncate_ack=True)
        tx._client = client
        payload = b'{"type":"test"}'

        result = await tx._send_async(payload, 2)

        self.assertEqual(result.length, len(payload))
        self.assertEqual(result.crc32, f'{zlib.crc32(payload):08x}')
        self.assertEqual(client.read_count, 2)

    async def test_discovers_only_formal_device(self):
        async def find_device(matches, **kwargs):
            service = SimpleNamespace(service_uuids=[SERVICE_UUID], local_name=None)
            formal = SimpleNamespace(name=None, address='A1')
            prototype = SimpleNamespace(name='Nivea-Ink-POC', address='A2')
            self.assertFalse(matches(prototype, service))
            self.assertFalse(matches(formal, service))
            service.local_name = 'Nivea-Ink'
            self.assertTrue(matches(formal, service))
            return formal

        with patch('ble_transport.transport.BleakScanner.find_device_by_filter', find_device):
            self.assertEqual((await BleTransport()._find_target_device(1)).address, 'A1')


if __name__ == '__main__':
    unittest.main()
