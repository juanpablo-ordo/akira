import unittest
from akira.desktop_tools import pin_hash,verify_pin,redact
from akira.document_reader import passages
class Desktop(unittest.TestCase):
    def test_pin(self):
        d=pin_hash("123456");self.assertTrue(verify_pin("123456",d));self.assertFalse(verify_pin("654321",d))
    def test_redaction(self):
        self.assertEqual(redact({"rows":[{"login":123,"net":4}]}),{"rows":[{"login":"[oculto]","net":4}]})
    def test_passages(self):
        self.assertIn("bitcoin",passages("a"*2000+" bitcoin análisis "+"z"*2000,"bitcoin"))
