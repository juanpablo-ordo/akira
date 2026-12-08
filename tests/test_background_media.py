import unittest,tempfile
from pathlib import Path
from akira.background_media import import_media,resolve_media,valid_name
from akira.studio_palette import normalize
class BackgroundMedia(unittest.TestCase):
    def test_copy_and_reuse(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"sample.png";p.write_bytes(b"test")
            a=import_media(root,p);b=import_media(root,p)
            self.assertEqual(a,b);self.assertTrue(valid_name(a));self.assertEqual(resolve_media(root,a).read_bytes(),b"test")
            self.assertIsNone(resolve_media(root,"../sample.png"))
            self.assertEqual(normalize({"background_file":"../sample.png"})["background_file"],"")
    def test_bounds(self):
        self.assertEqual(normalize({"background_opacity":100})["background_opacity"],65)
        self.assertEqual(normalize({"density":"wrong"})["density"],"Estándar")
