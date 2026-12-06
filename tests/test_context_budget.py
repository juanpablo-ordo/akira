import unittest,json
from akira.assistant import compact_context
class Budget(unittest.TestCase):
    def test_valid_json_and_limit(self):
        d={"proposal":{"symbol":"BTCUSDm","entry":100},"evidence":{"mt5_closed_bars":{"atr14":5},"external_research":{"headline":"x"*50000}}}
        s=compact_context(d,1300);p=json.loads(s)
        self.assertLessEqual(len(s.encode("utf-8")),1300)
        self.assertEqual(p["proposal"]["symbol"],"BTCUSDm")
        self.assertIn("mt5_closed_bars",p["evidence"])
if __name__=="__main__":unittest.main()
