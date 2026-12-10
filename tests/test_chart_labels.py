import unittest
from akira.chart_labels import axis_label

class ChartLabels(unittest.TestCase):
    def test_prices_are_distinct_not_three_significant_figures(self):
        self.assertEqual(axis_label(76842.60),"76,842.60")
        self.assertNotEqual(axis_label(76842.60),axis_label(76843.60))
    def test_broker_precision(self):
        self.assertEqual(axis_label(2657.403,digits=3),"2,657.403")
        self.assertEqual(axis_label(100,digits=0),"100")
    def test_zero_and_missing_are_distinct(self):
        self.assertEqual(axis_label(0),"0.00")
        for value in (None,True,float("nan"),float("inf")):self.assertEqual(axis_label(value),"Sin dato")
    def test_indicators_and_volume(self):
        self.assertEqual(axis_label(.0123,"macd"),"0.0123")
        self.assertEqual(axis_label(12345,"Volumen"),"12,345")
