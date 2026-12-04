"""Windows location and current weather. Never log response bodies, URLs or fixes."""
import datetime as dt
import gzip
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from protocol.validate import validate

ROOT = Path(__file__).resolve().parent
KIND = 'weather.current'
UTC = dt.timezone.utc


def read(path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def write(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)


def coordinates(fix):
    for key, limit in [('lat', 90), ('lon', 180)]:
        if type(fix[key]) not in (float, int) or not -limit <= fix[key] <= limit:
            raise ValueError('invalid location')
    return fix


def locate():
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    env = os.environ.copy()
    for secret in ('NIVEA_BRIDGE_PAIRING_KEY', 'NIVEA_GITHUB_TOKEN'):
        env.pop(secret, None)
    proc = subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-File',
                           str(ROOT/'WeatherLocation.ps1')], stdin=subprocess.DEVNULL, capture_output=True, timeout=32, env=env,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise OSError('position unavailable')
    fix = coordinates(json.loads(proc.stdout))
    if not -120 <= time.time()-fix['at'] <= 600:
        raise ValueError('old position')
    return fix


def locality(fix):
    lat, lon = map(math.radians, (fix['lat'], fix['lon']))
    def distance(row):
        phi, lam = math.radians(row[0]), math.radians(row[1])
        return math.sin((phi-lat)/2)**2 + math.cos(lat)*math.cos(phi)*math.sin((lam-lon)/2)**2
    with gzip.open(ROOT/'cities.json.gz','rt',encoding='utf8') as f:
        city = min(json.load(f), key=distance)
    if distance(city) > math.sin(100/12742)**2:
        raise ValueError('no nearby city')
    if len(city) > 4:
        return city[4] + '附近'
    return city[2]+' vicinity, '+city[3]


def condition(code):
    groups = [('clear','晴',[0]),('partly_cloudy','少云',[1,2]),('cloudy','阴',[3]),
              ('fog','雾',[45,48]),('rain','毛毛雨',[51,53,55,56,57]),
              ('rain','雨',[61,63,65,66,67]),('snow','雪',[71,73,75,77,85,86]),
              ('showers','阵雨',[80,81,82]),('thunderstorm','雷暴',[95,96,99])]
    return next(((k,t) for k,t,values in groups if code in values),('unknown','未知'))


def forecast(fix, name):
    params = dict(latitude=round(fix['lat'],3), longitude=round(fix['lon'],3), timezone='auto',
                  current='temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code',
                  hourly='precipitation_probability', daily='temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max',
                  forecast_days=6, timeformat='unixtime', temperature_unit='celsius',wind_speed_unit='kmh')
    url='https://api.open-meteo.com/v1/forecast?'+urllib.parse.urlencode(params)
    with urllib.request.urlopen(url,timeout=10) as r:
        raw=r.read(131073)
    if len(raw)>131072:
        raise ValueError('weather response too large')
    return packet(json.loads(raw),name)


def packet(response,name,include_forecast=True):
    c,h,d=(response[k] for k in ('current','hourly','daily'))
    stamp=c['time']
    if not -120 <= time.time()-stamp < 3600:
        raise ValueError('weather time outside live window')
    zone=ZoneInfo(response['timezone'])
    day=dt.datetime.fromtimestamp(stamp,zone).date()
    idx=next((i for i,t in enumerate(d['time']) if dt.datetime.fromtimestamp(t,zone).date()==day),None)
    hour=next((i for i,t in enumerate(h['time']) if t<=stamp<t+3600),None)
    code,text=condition(c['weather_code'])
    result=dict(type=KIND,schemaVersion=1,source='internet',provider='Open-Meteo',
        location={'name':name},updatedAt=dt.datetime.fromtimestamp(stamp,UTC).isoformat(timespec='milliseconds'),
        data=dict(temperatureC=c['temperature_2m'],relativeHumidity=c['relative_humidity_2m'],
                  conditionCode=code,conditionText=text,apparentTemperatureC=c.get('apparent_temperature'),
                  windSpeedKph=c.get('wind_speed_10m'),precipitationProbability=h['precipitation_probability'][hour] if hour is not None else None,
                  todayHighC=d['temperature_2m_max'][idx] if idx is not None else None,
                  todayLowC=d['temperature_2m_min'][idx] if idx is not None else None))
    if include_forecast and idx is not None and len(d['time']) >= idx + 6:
        days = []
        for i in range(idx + 1, idx + 6):
            code, text = condition(d['weather_code'][i])
            days.append(dict(date=dt.datetime.fromtimestamp(d['time'][i],zone).date().isoformat(),
                conditionCode=code,conditionText=text,highC=d['temperature_2m_max'][i],
                lowC=d['temperature_2m_min'][i],precipitationProbability=d['precipitation_probability_max'][i]))
        result['forecast'] = dict(localDate=day.isoformat(),timezone=response['timezone'],days=days)
    return validate(result)


class Collector:
    def __init__(self,folder,store):
        self.folder,self.store=folder,store
        self.fix=read(folder/'position.json')
        if self.fix:
            try:
                coordinates(self.fix)
                if not isinstance(self.fix['name'],str) or not 0 < self.fix['at'] <= time.time()+120:
                    raise ValueError()
            except (TypeError,KeyError,ValueError):
                self.fix=None
        cached=read(folder/'weather-forecast-v1.json')
        if cached:
            try:
                if cached['type']==KIND and cached['provider']=='Open-Meteo' and set(cached['location'])=={'name'}:
                    with store.lock:
                        store.put(cached)
                        store.error(KIND,'Weather cache restored')
            except (KeyError,ValueError,TypeError):
                pass
        self.next_location=self.next_weather=0
        self.position_failed=False
        self.location_error=None

    def poll(self,now,network_changed=False):
        if network_changed or now>=self.next_location:
            try:
                stage='Windows location unavailable'
                fix=locate()
                stage='City lookup unavailable'
                fix['name']=locality(fix)
                stage='Location cache unavailable'
                write(self.folder/'position.json',fix)
                self.fix=fix
                self.position_failed=False
                self.next_location=now+7200
            except Exception:
                self.location_error=stage
                self.position_failed=True
                self.next_location=now+300
            self.next_weather=0
        if now<self.next_weather:
            return
        try:
            stage=self.location_error or 'No valid location'
            fix=self.fix or coordinates(read(self.folder/'manual.json'))
            stage='Open-Meteo request or weather data unavailable'
            result=forecast(fix,fix['name'])
            stage='Weather publication conflict or validation failure'
            with self.store.lock:
                self.store.put(result)
                self.store.error(KIND,'Last known Windows location' if self.fix and self.position_failed else None)
            stage='Weather cache write failed'
            write(self.folder/'weather-forecast-v1.json',result)
            self.next_weather=now+1800
        except Exception:
            self.store.error(KIND,stage)
            self.next_weather=now+300


def run(store,stop,folder):
    folder.mkdir(parents=True,exist_ok=True)
    collector=Collector(folder,store)
    previous=None
    while not stop.is_set():
        try:
            network=tuple(sorted(socket.gethostbyname_ex(socket.gethostname())[2]))
        except OSError:
            network=()
        collector.poll(time.monotonic(),previous is not None and previous!=network)
        previous=network
        stop.wait(60)
