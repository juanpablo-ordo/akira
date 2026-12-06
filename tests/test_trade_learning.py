import unittest
from types import SimpleNamespace as S
from akira.trade_learning import attribute,metrics
class Learning(unittest.TestCase):
    def test_partial_exits_count_once(self):
        intents={"a":{"symbol":"BTCUSDm","frame":"H1","kind":"RUNNER","request":{"price":100},"profile":{"strategy":"RUNNER"}}}
        results={"a":{"code":"DEMO_BROKER_ACCEPTED","order":7,"risk":{"risk":10}}}
        def d(ticket,entry,vol,profit,order):
            return S(type=0,position_id=5,entry=entry,magic=502026,symbol="BTCUSDm",order=order,ticket=ticket,time=ticket,volume=vol,price=100,profit=profit,commission=-1,swap=0,fee=0)
        rows,excluded=attribute(intents,results,[d(1,0,1,0,7),d(2,1,.4,5,8),d(3,1,.6,8,9)],set(),0,(1,),(0,1),502026)
        self.assertEqual(len(rows),1);self.assertAlmostEqual(rows[0]["net_r"],1.0);self.assertEqual(metrics(rows)["n"],1)
        self.assertEqual(attribute(intents,results,[d(1,0,1,0,7),d(2,1,.4,5,8)],{5},0,(1,),(0,1),502026)[0],[])
if __name__=="__main__":unittest.main()
