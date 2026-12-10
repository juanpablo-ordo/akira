import unittest
from akira.layout_policy import columns_for_width


class LayoutPolicy(unittest.TestCase):
    def test_responsive_metrics(self):
        self.assertEqual(columns_for_width(1140),6)
        self.assertEqual(columns_for_width(650),3)
        self.assertEqual(columns_for_width(350),2)
        self.assertEqual(columns_for_width(100),1)
        self.assertEqual(columns_for_width(-1),1)
    def test_invalid_sizes(self):
        with self.assertRaises(ValueError):columns_for_width(100,min_cell=0)
        with self.assertRaises(ValueError):columns_for_width(100,max_columns=0)
