import unittest
from akira.adaptive import train,predict,risk_factor,regime
from akira.core import Profile
from dataclasses import replace
class Adaptive(unittest.TestCase):
    def test_insufficient(self):
        self.assertIsNone(predict(train([]),[0]*8))
    def test_cap_never_increases(self):
        p=replace(Profile(),volatility_guard=True)
        self.assertEqual(risk_factor(p,{"local":{"atr_ratio":.5}}),1)
        self.assertEqual(risk_factor(p,{"local":{"atr_ratio":2}}),.5)
    def test_purge(self):
        r=[{"features":[float(i%2)]*8,"net_r":1 if i%2 else -1,"opened_at":i,"closed_at":i+1000} for i in range(200)]
        self.assertEqual(train(r)["status"],"INSUFFICIENT_PURGED_SAMPLE")
if __name__=="__main__":unittest.main()
