import unittest
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from akira.core import Core, Profile, Proposal, Review, protective_stop
from akira.market import Bar, indicators

def propose(core,s="BTCUSDm",side=1):
    _, rev=core.profile(s)
    return Proposal(s,rev,side,100,100-10*side,100+20*side,10000)
def approve(p):
    return Review(p.id,p.symbol,p.revision,"approve",9999,("bar",))
def reserve(c,p,loss=lambda v:v*100,gain=lambda v:v*200,review=None):
    return c.reserve(p,1,approve(p) if review is None else review,{"bar"},loss,gain,.01,.01,1,100)

class Tests(unittest.TestCase):
    def test_limits_not_raised(self):
        c=Core(global_risk=25)
        p,r=c.profile("BTCUSDm")
        c.apply("BTCUSDm",replace(p,risk_usd=25),r)
        for cost in (38,51.05):
            out=reserve(c,propose(c),lambda v:cost*v/.01)
            self.assertEqual(out["code"],"RISK_MIN_VOLUME")
            self.assertEqual(out["authorized"],25)
        self.assertEqual(c.profile("BTCUSDm")[0].risk_usd,25)
    def test_independent_profiles_and_stale(self):
        c=Core(); old=propose(c)
        p,r=c.profile("BTCUSDm"); c.apply("BTCUSDm",replace(p,risk_usd=1),r)
        self.assertEqual(c.profile("XAUUSDm")[1],1)
        self.assertEqual(reserve(c,old)["code"],"STALE")
    def test_concurrent_global_cap(self):
        c=Core(global_risk=3)
        with ThreadPoolExecutor(2) as ex:
            results=list(ex.map(lambda s:reserve(c,propose(c,s)),("BTCUSDm","XAUUSDm")))
        self.assertTrue(all(x["code"]=="SIM_RESERVED" for x in results))
        self.assertLessEqual(c.snapshot()["reserved"],3)
    def test_review_id_required(self):
        c=Core(); p=propose(c); bad=approve(propose(c))
        self.assertEqual(reserve(c,p,review=bad)["code"],"AI_INVALID")
    def test_protection_values(self):
        for field in ("breakeven_r","trail_r","trail_atr"):
            with self.assertRaises(ValueError):replace(Profile(),**{field:100})
    def test_trail_both_sides(self):
        c=Core()
        for side in (-1,1):
            p=propose(c,side=side); profile=Profile(offset_usd=2)
            value=protective_stop(p,profile,p.stop,100+side*20,3,1,1,True)
            self.assertGreater(side*(value-p.entry),0)
            self.assertIsNone(protective_stop(p,profile,value,100+side*15,3,1,1,True))
    def test_no_early_breakeven(self):
        p=propose(Core())
        self.assertIsNone(protective_stop(p,Profile(),90,103,2,1,1,True))
    def test_duplicate(self):
        c=Core(); p=propose(c)
        self.assertEqual(reserve(c,p)["code"],"SIM_RESERVED")
        self.assertEqual(reserve(c,p)["code"],"DUPLICATE")
    def test_cooldown_idempotent(self):
        c=Core(); until=c.record_loss("BTCUSDm",1,1000)
        self.assertEqual(c.record_loss("BTCUSDm",1,1100),until)
        self.assertEqual(until,2700)
    def test_open_bars_rejected(self):
        bars=[Bar(i*900,100,101,99,100,1) for i in range(50)]
        with self.assertRaises(ValueError):indicators(bars,"M15",49*900)
        self.assertEqual(indicators(bars,"M15",50*900)["rsi14"],50)
    def test_rr_configured(self):
        c=Core(); p,r=c.profile("BTCUSDm"); c.apply("BTCUSDm",replace(p,min_rr=1.5),r)
        self.assertEqual(reserve(c,propose(c),gain=lambda v:160*v)["code"],"SIM_RESERVED")

if __name__=="__main__":
    unittest.main()
