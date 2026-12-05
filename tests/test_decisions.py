import unittest
from akira.core import Core
from akira.market import Bar
from akira.decision import ranked
from akira.research_replay import replay_portfolio
class Decisions(unittest.TestCase):
    def test_bad_quote(self):
        p,r=Core().profile("BTCUSDm")
        d={"frame":"M30","bars":[Bar(0,100,101,99,100,10)],"bid":100,"ask":99,"tick_time":100}
        self.assertEqual(ranked("BTCUSDm",p,r,d,100)[1]["code"],"STALE_OR_INVALID_QUOTE")
    def test_higher_frame_required(self):
        bars=[Bar(i*1800,100,101,99,100,10) for i in range(60)]
        p,r=Core().profile("BTCUSDm")
        d={"frame":"M30","bars":bars,"bid":100,"ask":100.01,"tick_time":108000}
        self.assertEqual(ranked("BTCUSDm",p,r,d,108000)[1]["code"],"HIGHER_FRAME_UNAVAILABLE")
    def test_replay_flat(self):
        bars=[Bar(i*1800,100,101,99,100,10) for i in range(110)]
        p,_=Core().profile("BTCUSDm")
        self.assertEqual(replay_portfolio("BTCUSDm",p,bars,.01)["closed"],0)
if __name__=="__main__":unittest.main()
