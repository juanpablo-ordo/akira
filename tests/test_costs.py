import unittest
from akira.costs import cost_budget,stress_levels
class Costs(unittest.TestCase):
    def test_bid_ask_slip(self):
        self.assertEqual(stress_levels(1,"STOP",100,90,120,1),(101,89,119))
        self.assertEqual(stress_levels(-1,"LIMIT",100,110,80,1),(100,111,81))
        self.assertEqual(cost_budget(5,2,3),11)
    def test_invalid(self):
        with self.assertRaises(ValueError):stress_levels(1,"RUNNER",100,90,101,1)
if __name__=="__main__":unittest.main()
