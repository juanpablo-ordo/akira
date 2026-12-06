import unittest
from akira.runner_policy import partial_volume,extension
class RunnerPolicy(unittest.TestCase):
    def test_min_lot(self):
        self.assertIsNone(partial_volume(.01,.01,.01,50))
        self.assertAlmostEqual(partial_volume(.04,.01,.01,50),.02)
    def test_extension_requires_protection_and_confirmation(self):
        self.assertIsNone(extension(1,100,99,120,120,118,4,117,112,108,28,1))
        self.assertEqual(extension(1,100,105,120,120,118,4,117,112,108,28,1),124)
        self.assertIsNone(extension(1,100,105,120,124,118,4,117,112,108,28,1))
if __name__=="__main__":unittest.main()
