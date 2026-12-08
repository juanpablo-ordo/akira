import unittest,tempfile
from pathlib import Path
from akira.readable import readable,friendly_error
from akira.connectivity import initialize,configure_terminal
class UIReadability(unittest.TestCase):
    def test_render(self):
        msg=readable({"balance":50,"side":-1,"code":"RISK_MIN_VOLUME","positions":[],"tick_time":1796680000})
        self.assertIn("Saldo: 50",msg);self.assertIn("Dirección: Venta",msg);self.assertIn("lote mínimo",msg);self.assertIn("Sin registros",msg);self.assertIn("UTC",msg);self.assertNotIn('{"',msg)
    def test_error(self):self.assertIn("conector MT5",friendly_error("MT5",ImportError("numpy._core.multiarray failed to import")))
    def test_connection(self):
        class API:
            def initialize(self,*args,**kwargs):self.args=args;self.kwargs=kwargs;return True
        api=API()
        try:
            configure_terminal("");self.assertTrue(initialize(api));self.assertEqual(api.args,())
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"terminal64.exe";p.touch();configure_terminal(str(p));self.assertTrue(initialize(api));self.assertEqual(api.args,(str(p.resolve()),))
        finally:configure_terminal("")
