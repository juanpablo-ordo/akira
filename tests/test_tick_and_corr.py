import unittest
from akira.correlations import correlate
from akira.tick_lab import Tick,replay_ticks
from akira.core import Profile
class Research(unittest.TestCase):
    def test_common_dates(self):
        a={str(i).zfill(3):100+i for i in range(35)}
        b={k:2*v for k,v in a.items()}
        self.assertAlmostEqual(correlate(a,b)["recent_30"]["r"],1)
    def test_invalid_tick(self):
        with self.assertRaises(ValueError):Tick(1,100,99)
        self.assertEqual(replay_ticks("BTCUSDm",Profile(),[],[])["status"],"INSUFFICIENT_HISTORY")
if __name__=="__main__":unittest.main()
