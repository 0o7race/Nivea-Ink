"""Public-location API and compatibility check. No personal location is collected."""
import argparse
import copy
import json
import socket
import subprocess
import unittest
from datetime import date, timedelta

import bridge
import weather
from protocol.validate import validate, Invalid
from test_m5 import loopback

def request(address, key, path, negotiated=False):
    version = 'X-Nivea-Weather: forecast-v1\r\n' if negotiated else ''
    headers = f'Host: 127.0.0.1\r\nAuthorization: Bearer {key}\r\n'
    with socket.create_connection(address, timeout=3) as conn:
        conn.sendall(f'GET /api/v1/{path} HTTP/1.0\r\n{headers}{version}\r\n'.encode())
        with conn.makefile('rb') as stream:
            return stream.read(65537)

def public_forecast():
    point = {'lat':35.6895,'lon':139.6917}
    return weather.forecast(point, weather.locality(point))

class ForecastTests(unittest.TestCase):
    def test_public_place_labels(self):
        self.assertEqual(weather.locality(dict(lat=36.0611,lon=103.8343)), '兰州附近')
        self.assertEqual(weather.locality(dict(lat=35.6895,lon=139.6917)), '东京附近')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--legacy', required=True)
    p.add_argument('--forecast', required=True)
    args = p.parse_args()
    payload = public_forecast()
    forecast = payload['forecast']
    assert forecast['timezone'] == 'Asia/Tokyo' and len(forecast['days']) == 5
    today = date.fromisoformat(forecast['localDate'])
    assert [d['date'] for d in forecast['days']] == [
        (today + timedelta(days=i)).isoformat() for i in range(1,6)]
    print('PASS real Open-Meteo HTTPS for public Tokyo coordinates, next five local calendar days')
    invalid = copy.deepcopy(payload)
    invalid['forecast']['days'][1]['date'] = invalid['forecast']['days'][0]['date']
    try:
        validate(invalid)
    except Invalid as error:
        assert error.code == 'WEATHER_DATE'
    else:
        raise AssertionError('duplicate local date accepted')
    store = bridge.Store()
    store.put(payload)
    with loopback(store) as (address, key):
        assert b'401' in request(address, 'invalid', 'weather/current', True).splitlines()[0]
        old = request(address, key, 'weather/current')
        new = request(address, key, 'weather/current', True)
        assert subprocess.run([args.legacy],input=old).returncode == 0
        assert subprocess.run([args.forecast,'0'],input=old).returncode == 0
        assert subprocess.run([args.forecast,'5'],input=new).returncode == 0
        for negotiated in (False, True):
            snapshot = request(address, key, 'snapshot', negotiated)
            item = json.loads(snapshot.split(b'\r\n\r\n',1)[1])['modules']['weather.current']
            assert ('forecast' in item['snapshot']) == negotiated
            assert set(item['snapshot']['location']) == {'name'}
        with store.lock:
            store.data[weather.KIND] = invalid
        assert subprocess.run([args.forecast,'5'],input=request(address,key,'weather/current',True)).returncode == 1
    print('\nPASS Bearer, W1 legacy body, W2 legacy fallback, W3 five-day projection and invalid date rejection')

if __name__ == '__main__':
    main()
