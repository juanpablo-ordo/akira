import unittest,time,json
from types import SimpleNamespace
from akira.core import Core,Proposal
from akira.review import decode
from akira.demo import DemoGateway
from akira.strategies import proposals
from akira.market import Bar

class Next(unittest.TestCase):
    def test_real_account_without_identity_rejected(self):
        api=SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_TRADE_MODE_REAL=2,account_info=lambda:SimpleNamespace(trade_mode=2,currency="USD",login=1,server="s"))
        with self.assertRaises(RuntimeError):DemoGateway(Core(),None,api)._check(api)
    def test_review_exact_context(self):
        p=Proposal("BTCUSDm",1,1,100,90,120,1000)
        d={"proposal_id":p.id,"symbol":p.symbol,"revision":1,"verdict":"approve","valid_until":900,"evidence_ids":["x"]}
        self.assertTrue(decode(json.dumps(d),p,{"x"},800).valid(p,800,{"x"}))
        for change in ({"revision":True},{"evidence_ids":["invented"]},{"verdict":"reject"},{"proposal_id":"wrong"}):
            with self.assertRaises(ValueError):decode(json.dumps({**d,**change}),p,{"x"},800)
    def test_no_direction_flat(self):
        bars=[Bar(i*1800,100,101,99,100,10) for i in range(70)]
        p,r=Core().profile("BTCUSDm")
        self.assertEqual(proposals("BTCUSDm",p,r,bars,70*1800),[])
if __name__=="__main__":unittest.main()
