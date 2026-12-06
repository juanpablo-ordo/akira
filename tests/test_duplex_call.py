import unittest
from types import SimpleNamespace
from akira.duplex_call import DuplexCall
class Duplex(unittest.TestCase):
    def test_interrupt(self):
        c=DuplexCall(None,None,None,0,lambda _:None);calls=[]
        c.speaking=True;c.synth=SimpleNamespace(stop_speaking_async=lambda:calls.append(1))
        c.interrupt();self.assertEqual(c.revision,1);self.assertEqual(calls,[1]);self.assertTrue(c.interrupted)
    def test_stop_before_run(self):
        c=DuplexCall(None,None,None,0,lambda _:None);c.stop()
        self.assertEqual(c.run("es-ES",lambda _:None,lambda *_:None),"Llamada cancelada")
