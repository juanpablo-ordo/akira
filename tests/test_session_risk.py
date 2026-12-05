import unittest
from datetime import datetime,timezone
from types import SimpleNamespace as S
from akira.session_risk import session
from akira.core import Core
class SessionRisk(unittest.TestCase):
    def test_trade_deals_only(self):
        now=datetime(2026,12,5,14,tzinfo=timezone.utc)
        base=dict(time=now.timestamp()-60,profit=-4,commission=-1,swap=0,fee=0,symbol="BTCUSDm",entry=1,ticket=9,type=0)
        api=S(DEAL_TYPE_BUY=0,DEAL_TYPE_SELL=1,DEAL_ENTRY_OUT=1,DEAL_ENTRY_INOUT=2,DEAL_ENTRY_OUT_BY=3,
              history_deals_get=lambda *args:[S(**base),S(**{**base,"type":2,"profit":500})])
        d=session(api,now);self.assertEqual(d["net_usd"],-5);self.assertEqual(d["last_loss"]["BTCUSDm"][0],9)
    def test_daily_limit_updates_revision(self):
        c=Core();_,r=c.profile("BTCUSDm");c.set_daily(3)
        self.assertEqual(c.snapshot()["daily_limit"],3);self.assertGreater(c.profile("BTCUSDm")[1],r)
if __name__=="__main__":unittest.main()
