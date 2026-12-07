import unittest,io,tempfile,json
from pathlib import Path
from akira.assistant import read_sse,InferenceError
from akira.article_text import allowed,extract
from akira.knowledge import recall
from akira.audio_level import rms
from akira.report_compare import compare
from akira.profile_import import read_profiles
from akira.core import Profile,SYMBOLS
class Completion(unittest.TestCase):
    def test_sse(self):
        chunks=[]
        raw=b'data: {"choices":[{"delta":{"content":"Hola"}}]}\n\ndata: {"choices":[{"delta":{"content":" mundo"}}]}\n\ndata: [DONE]\n'
        self.assertEqual(read_sse(io.BytesIO(raw),chunks.append),"Hola mundo");self.assertEqual(chunks,["Hola"," mundo"])
        with self.assertRaises(InferenceError):read_sse(io.BytesIO(raw),chunks.append,lambda:True)
        with self.assertRaises(InferenceError):read_sse(io.BytesIO(raw.split(b"data: [DONE]")[0]),chunks.append)
    def test_article(self):
        self.assertTrue(allowed("https://www.federalreserve.gov/press/a.htm"))
        for url in ("http://www.federalreserve.gov/a","https://www.federalreserve.gov.evil.test/a","https://127.0.0.1/a","https://www.federalreserve.gov:444/a"):
            self.assertFalse(allowed(url))
        self.assertIn("monetary policy",extract("<nav><p>navigation repeated navigation navigation</p></nav><article><p>The monetary policy committee issued a public statement.</p></article>"))
        self.assertNotIn("navigation",extract("<nav><p>navigation repeated navigation navigation</p></nav>"))
    def test_memory(self):
        rows={"a":{"turns":[("user","Bitcoin tendencia"),("assistant","Anterior análisis de Bitcoin")],"stamp":1}}
        self.assertIn("Anterior análisis",recall("Bitcoin",[],rows));self.assertEqual(recall("piano",[],rows),"")
    def test_pcm(self):
        self.assertEqual(rms(b""),0.);self.assertAlmostEqual(rms(b"\x00\x40"*16),.5)
    def test_compare(self):
        a={"scope":"a","currency":"USD","filter":"Todos","from_utc":"2026-01-01T00:00:00+00:00","to_utc":"2026-01-02T00:00:00+00:00","version":"1","summary":{"net":2}}
        b={**a,"from_utc":"2026-01-02T00:00:00+00:00","to_utc":"2026-01-03T00:00:00+00:00","version":"2","summary":{"net":3}}
        self.assertEqual(compare(a,b)["delta"]["net"],1);self.assertEqual(compare(a,a)["status"],"NOT_COMPARABLE")
    def test_profile_import(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"settings.json";p.write_text(json.dumps({"schema":1,"profiles":{s:vars(Profile()) for s in SYMBOLS},"global_limit":4,"daily_limit":3,"options":{"pin":"do not import"}}))
            self.assertNotIn("options",read_profiles(p))
