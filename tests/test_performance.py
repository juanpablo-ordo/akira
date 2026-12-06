import unittest
from akira.performance import summarize
class Performance(unittest.TestCase):
    def test_net_costs_and_drawdown(self):
        rows=[dict(time=1,ticket=1,profit=10,commission=-1,swap=0,fee=0,net=9),dict(time=2,ticket=2,profit=-3,commission=-1,swap=-1,fee=0,net=-5)]
        s=summarize(rows);self.assertEqual(s["net"],4);self.assertEqual(s["realized_flow_drawdown"],5)
if __name__=="__main__":unittest.main()
