import pathlib
import tempfile
import unittest
from unittest.mock import patch
import time
import bridge
import weather as w


class WeatherTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=pathlib.Path(tmp.name)
        self.store=bridge.Store()
        self.c=w.Collector(self.folder,self.store)
        self.fix={'lat':52.52,'lon':13.41,'at':time.time()}
        stamp=int(time.time())-5
        self.response=dict(timezone='Europe/Berlin',current=dict(time=stamp,temperature_2m=12,
            relative_humidity_2m=62,weather_code=3),hourly=dict(time=[stamp],precipitation_probability=[0]),
            daily=dict(time=[stamp],temperature_2m_max=[15],temperature_2m_min=[2]))
        self.location= self.start('locate',return_value=self.fix)
        self.city=self.start('locality',return_value='City A')
        self.api=self.start('forecast',side_effect=lambda fix,name:w.packet(self.response,name))

    def start(self,name,**kwargs):
        p=patch.object(w,name,**kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def status(self):
        return self.store.snapshot()['modules'][w.KIND]['status']

    def test_permission_and_recovery(self):
        self.location.side_effect=PermissionError()
        self.c.poll(0)
        self.assertEqual(self.status(),'no_data')
        self.location.side_effect=None
        self.c.poll(300)
        self.assertEqual(self.status(),'live')
        self.assertEqual(set(self.store.data[w.KIND]['location']),{'name'})

    def test_weather_cache_offline_restore(self):
        self.c.poll(0)
        first=self.store.data[w.KIND]
        self.api.side_effect=TimeoutError()
        self.c.poll(1801)
        self.assertEqual(self.status(),'cached')
        self.assertEqual(self.store.data[w.KIND],first)
        self.store=bridge.Store()
        self.c=w.Collector(self.folder,self.store)
        self.assertEqual(self.status(),'cached')
        self.assertEqual(self.store.data[w.KIND],first)
        self.api.side_effect=lambda f,n:w.packet(self.response,n)
        self.c.poll(2000)
        self.assertEqual(self.status(),'live')

    def test_city_movement_and_conflict(self):
        self.c.poll(0)
        self.city.return_value='City B'
        self.c.poll(60,True)
        self.assertEqual(self.store.data[w.KIND]['location']['name'],'City A')
        self.response['current']['time']+=1
        self.c.poll(361)
        self.assertEqual(self.store.data[w.KIND]['location']['name'],'City B')
        self.assertEqual(self.status(),'live')

    def test_denied_retains_last_location(self):
        self.c.poll(0)
        self.location.side_effect=PermissionError()
        self.c.poll(7200)
        self.assertEqual(self.status(),'cached')
        self.assertEqual(self.api.call_args.args[1],'City A')

    def test_manual_and_local_day(self):
        self.location.side_effect=PermissionError()
        w.write(self.folder/'manual.json',dict(self.fix,name='Manual'))
        self.c.poll(0)
        p=self.store.data[w.KIND]
        self.assertEqual(p['location'],{'name':'Manual'})
        self.assertEqual((p['data']['precipitationProbability'],p['data']['todayHighC']),(0,15))
