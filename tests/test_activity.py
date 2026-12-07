import unittest
from akira.activity import preview,format_event
from akira.core import Core,SYMBOLS
class Activity(unittest.TestCase):
    def test_stale_preview(self):
        self.assertEqual(preview({"time":1},{},now=100)[0]["code"],"STALE_SNAPSHOT")
    def test_closed_quote(self):
        c=Core();p={s:c.profile(s) for s in SYMBOLS}
        rows=preview({"time":100,"symbols":{}},p,now=100)
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["mode"]=="READ_ONLY" for r in rows))
        self.assertTrue(all(r["code"]=="QUOTE_STALE_OR_SESSION_CLOSED" for r in rows))
    def test_format(self):
        text=format_event({"stage":"AI_REVIEW","symbol":"BTCUSDm","frame":"H1","side":1,"kind":"LIMIT","entry":100,"stop":90,"target":130})
        self.assertIn("BUY LIMIT",text);self.assertIn("SL 90.00",text)
