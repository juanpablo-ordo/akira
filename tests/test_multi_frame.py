import unittest
from dataclasses import replace
from akira.core import Profile,Core,Proposal,Review
from akira.multi_frame import data_for
class MultiFrame(unittest.TestCase):
    def test_profile(self):
        self.assertEqual(Profile(frame="M30",extra_frames=["M30","H4","M15"]).extra_frames,("M15","H4"))
        with self.assertRaises(ValueError):Profile(extra_frames=["M1"])
    def test_projection(self):
        d={"frame":"H4","bars":[4],"histories":{"M15":[1],"H1":[3],"H4":[4]}}
        self.assertEqual(data_for(d,"M15")["higher"],{"H1":[3],"H4":[4]})
    def test_disabled_frame(self):
        c=Core();p,rev=c.profile("BTCUSDm");q=Proposal("BTCUSDm",rev,1,100,90,120,10000,frame="H4")
        r=Review(q.id,q.symbol,rev,"approve",9999,("bar",))
        self.assertEqual(c.reserve(q,1,r,{"bar"},lambda v:100*v,lambda v:200*v,.01,.01,1,100)["code"],"FRAME_DISABLED")
