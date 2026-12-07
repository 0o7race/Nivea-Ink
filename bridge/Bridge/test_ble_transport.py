import asyncio
import json
import unittest
import zlib
from ble_transport.transport import BleTransport
from ble_transport.protocol import HEADER_STRUCT

class FakeClient:
    is_connected = True
    mtu_size = 23
    def __init__(self, transport, payload):
        self.transport = transport
        self.payload = payload
        self.frames = []
    async def write_gatt_char(self, char, data, response):
        self.frames.append(data)
        magic, msg, index, total, length, crc = HEADER_STRUCT.unpack_from(data)
        if index + 1 == total:
            ack = {'status':'ok', 'msgId':msg, 'len':length, 'crc32':f'{crc:08x}', 'chunks':total}
            self.transport._on_ack_notification(None, bytearray(json.dumps(ack).encode()))

class TransportTest(unittest.IsolatedAsyncioTestCase):
    async def test_small_mtu_frames_and_ack(self):
        payload = b'{"type":"test","data":"hello"}'
        tx = BleTransport()
        tx._op_lock = asyncio.Lock()
        tx._tx_lock = asyncio.Lock()
        client = FakeClient(tx, payload)
        tx._client = client
        result = await tx._send_async(payload, 2)
        self.assertEqual(result.length, len(payload))
        self.assertEqual(result.crc32, f'{zlib.crc32(payload):08x}')
        self.assertTrue(all(len(frame) <= 20 for frame in client.frames))
        self.assertEqual(b''.join(frame[HEADER_STRUCT.size:] for frame in client.frames), payload)

if __name__ == '__main__': unittest.main()
