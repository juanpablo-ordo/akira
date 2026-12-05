import unittest
from akira.commands import parse
class Commands(unittest.TestCase):
    def test_explicit(self):
        self.assertEqual(parse("mete una orden ahora en oro"),("order","XAUUSDm"))
        self.assertEqual(parse("activa BTC"),("enable","BTCUSDm"))
        self.assertEqual(parse("pausa Akira"),("pause",None))
        self.assertIsNone(parse("¿Qué pasaría si te digo mete una orden ahora?"))
        self.assertIsNone(parse("no actives BTC"))
if __name__=="__main__":unittest.main()
