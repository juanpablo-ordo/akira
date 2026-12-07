import unittest
from dataclasses import replace
from akira.assistant import runtime_state,configure_runtime,slot
from akira.core import Profile,Proposal,protective_stop
from akira.hardware import select_model
class RuntimeLock(unittest.TestCase):
    def test_epoch(self):
        before=runtime_state()["epoch"];configure_runtime(2,"test")
        try:
            self.assertGreater(runtime_state()["epoch"],before)
            with slot():self.assertEqual(runtime_state()["active"],1)
            self.assertEqual(runtime_state()["active"],0)
        finally:configure_runtime()
    def test_lock(self):
        p=Proposal("BTCUSDm",1,1,100,90,130,1000)
        profile=replace(Profile(),lock_profit_r=.5)
        self.assertEqual(protective_stop(p,profile,90,110,2,1,1,True),106)
        self.assertIsNone(protective_stop(p,profile,90,105,2,1,1,True))
    def test_low_vram(self):
        d={"available_ram_gib":10,"logical_cpu":8,"suggested_gpu_layers":6,"suggested_threads":4,"suggested_context":4096,"nvidia":{"total_mib":4096,"free_mib":1600}}
        r=select_model(d,True);self.assertEqual(r["context"],2048);self.assertEqual(r["slots"],1)
