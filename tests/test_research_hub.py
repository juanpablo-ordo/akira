import unittest,time
from akira.research_hub import ResearchHub,event_guard
class Research(unittest.TestCase):
    def test_scoped_snapshot(self):
        h=ResearchHub([("btc",("BTCUSDm",),90,300,lambda:{"observed":time.time(),"x":1})])
        try:
            h.tick()
            for _ in range(40):
                h.tick()
                if h.snapshot("BTCUSDm")["btc"]["status"]=="OK":break
                time.sleep(.01)
            self.assertEqual(h.snapshot("XAUUSDm"),{})
            self.assertEqual(h.evidence("BTCUSDm")["btc"]["data"]["x"],1)
        finally:h.close()
    def test_official_release_guard(self):
        now=10000
        evidence={"BLS":{"data":[{"title":"Consumer Price Index","published":now-60}]}}
        self.assertEqual(event_guard("XAUUSDm",evidence,now)["code"],"RECENT_OFFICIAL_MACRO_RELEASE")
        self.assertIsNone(event_guard("XAUUSDm",evidence,now+1800))
if __name__=="__main__":unittest.main()
