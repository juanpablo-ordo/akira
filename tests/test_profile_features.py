import unittest
from dataclasses import replace
from akira.core import Core,Profile
from akira.strategies import proposals
from akira.market import Bar
class Profiles(unittest.TestCase):
    def test_fixed_lot_validation(self):
        with self.assertRaises(ValueError):replace(Profile(),lot_mode="fixed",fixed_lot=0)
    def test_strategy_filter(self):
        bars=[Bar(i*1800,100,101,99,100,10) for i in range(70)]
        self.assertEqual(proposals("BTCUSDm",replace(Profile(),strategy="PENDINGS"),1,bars,126000),[])
if __name__=="__main__":unittest.main()
