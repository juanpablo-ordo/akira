import unittest,tempfile,json,math
from pathlib import Path
from akira.gestures import compose,validate,GestureLibrary,Motion,CHANNELS,identity
from akira.studio_palette import normalize,palette,PRESETS
from dataclasses import asdict
class Studio(unittest.TestCase):
    def test_validate_and_sample(self):
        g=compose("Hablando",2)
        for t in (0,.2,1,10):
            for k,v in g.sample(t).items():self.assertTrue(CHANNELS[k][0]<=v<=CHANNELS[k][1])
        row=asdict(g);row["duration"]=float("nan")
        with self.assertRaises(ValueError):validate(row)
    def test_persistent_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            lib=GestureLibrary(d)
            for i in range(12):lib.choose("Pensando",i)
            self.assertEqual(len(lib.rows),4);self.assertGreater(lib.reused,0)
            fresh=GestureLibrary(d);self.assertEqual(set(fresh.rows),set(lib.rows));fresh.choose("Pensando",0)
            self.assertEqual(fresh.reused,1)
    def test_corrupt_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"gestures-v1.json";p.write_text("broken")
            lib=GestureLibrary(d);lib.choose("Error",0);self.assertEqual(p.read_text(),"broken")
    def test_motion_bounded_layers(self):
        m=Motion();m.set_state("Hablando")
        for _ in range(20):m.trigger("Confirmado",m.last)
        self.assertLessEqual(len(m.active),2)
        values=m.step(m.last+.05)
        for k,v in values.items():self.assertTrue(CHANNELS[k][0]<=v<=CHANNELS[k][1])
    def test_palette(self):
        self.assertEqual(normalize({"theme":"Azul nocturno"})["theme"],"AKIRA Original")
        p=normalize({"colors":{"accent":"url(evil)","bg":"#123456"},"glow":200})
        self.assertEqual(p["colors"],{"bg":"#123456"});self.assertEqual(p["glow"],100)
        self.assertIn("Carbono",PRESETS)
