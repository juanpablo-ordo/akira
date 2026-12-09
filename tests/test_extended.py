import unittest,tempfile,time
from pathlib import Path
from dataclasses import replace
from akira.core import Core
from akira.store import Store
from akira.feeds import Liquidations,normalize_book,normalize_liquidations
from akira.analytics import extra,replay
from akira.market import Bar

class Extended(unittest.TestCase):
    def test_liquidation_connection_is_observed(self):
        feed=Liquidations()
        self.assertEqual(feed.connection_status(),"No conectado")
        feed.status="Suscripción solicitada"
        self.assertEqual(feed.connection_status(),"Suscripción solicitada")
        feed.status="Degradado"
        self.assertEqual(feed.connection_status(),"Degradado")
        feed.stop()
        self.assertEqual(feed.connection_status(),"Detenido")

    def test_store_separate_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d);c,o=s.load();p,r=c.profile("BTCUSDm");c.apply("BTCUSDm",replace(p,risk_usd=25),r)
            s.save(c,{"background":True});n,o=s.load()
            self.assertEqual(n.profile("BTCUSDm")[0].risk_usd,25);self.assertEqual(n.profile("XAUUSDm")[0].risk_usd,2)
            s.event("test",{"x":1});self.assertEqual(s.history()[0]["payload"],{"x":1})
    def test_book_identity(self):
        row={"retCode":0,"result":{"s":"BTCUSDT","ts":100000,"a":[["101","2"]],"b":[["99","3"]]}}
        self.assertEqual(normalize_book(row)["bids"],[[99.,3.]])
        row["result"]["s"]="ETHUSDT"
        with self.assertRaises(ValueError):normalize_book(row)
    def test_liquidation_not_invented(self):
        now=1000;r={"T":1000000,"s":"BTCUSDT","S":"Buy","v":"2","p":"100"}
        self.assertEqual(len(normalize_liquidations({"topic":"allLiquidation.BTCUSDT","data":[r,{**r,"p":"nan"},{**r,"s":"ETHUSDT"}]},now)),1)
        self.assertEqual(normalize_liquidations({"topic":"bad","data":[r]},now),[])
    def test_analytics_flat(self):
        bars=[Bar(i*1800,100,101,99,100,10) for i in range(60)]
        d=extra(bars,"M30",60*1800)
        self.assertEqual(d["adx14_simple"],0);self.assertEqual(d["vwap20"],100)
        p,_=Core().profile("BTCUSDm");self.assertEqual(replay("BTCUSDm",p,bars,1)["closed"],0)

if __name__=="__main__":unittest.main()

