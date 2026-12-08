import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from akira.hardware import select_model


class OfflineChoice(unittest.TestCase):
    def test_included_model_and_memory_floor(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable',str(Path(folder)/'AKIRA.exe')):
            hw={'available_ram_gib':5,'suggested_threads':2}
            plan=select_model(hw,True)
            self.assertEqual((plan['model'],plan['context'],plan['layers']),('gemma',1024,0))
            hw['available_ram_gib']=10
            self.assertEqual(select_model(hw,True)['context'],2048)
            hw['available_ram_gib']=2
            with self.assertRaisesRegex(RuntimeError,'4 GB'):select_model(hw,True)
