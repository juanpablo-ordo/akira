import unittest
from unittest.mock import patch
from akira.upgrade import validate
class Upgrade(unittest.TestCase):
    def test_legacy_lineage_rejected(self):
        with patch("akira.upgrade.check",return_value={"status":"SIGNED_UPDATE_AVAILABLE","product":"AKIRA.Legacy"}):
            with self.assertRaises(ValueError):validate("missing.exe","missing.json","0.5.2")
if __name__=="__main__":unittest.main()
