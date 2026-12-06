import unittest
from akira.assistant import parse_json_object
class JsonContract(unittest.TestCase):
    def test_accept(self):
        self.assertEqual(parse_json_object('{"ok":true}'),{"ok":True})
        self.assertEqual(parse_json_object('```json\n{"ok":true}\n```'),{"ok":True})
    def test_reject(self):
        for bad in ('texto {"ok":true}','{"ok":true,"ok":false}','{"x":NaN}','[true]','{"ok":true} {"ok":false}'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):parse_json_object(bad)
if __name__=="__main__":unittest.main()
