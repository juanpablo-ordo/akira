import unittest,tempfile
from pathlib import Path
from akira.readable import readable,friendly_error,assistant_activity
from akira.connectivity import initialize,configure_terminal
class UIReadability(unittest.TestCase):
    def test_render(self):
        msg=readable({"balance":50,"side":-1,"code":"RISK_MIN_VOLUME","positions":[],"tick_time":1796680000})
        self.assertIn("Saldo: 50",msg);self.assertIn("Dirección: Venta",msg);self.assertIn("lote mínimo",msg);self.assertIn("Sin registros",msg);self.assertIn("UTC",msg);self.assertNotIn('{"',msg)
    def test_error(self):self.assertIn("conector MT5",friendly_error("MT5",ImportError("numpy._core.multiarray failed to import")))
    def test_home_activity_matches_the_actual_job_and_model(self):
        self.assertEqual(assistant_activity({}, "En espera", False, False, False), "Iniciar IA en IA y voz")
        self.assertEqual(assistant_activity({"runtime-start"}, "En espera", False, False, False), "Iniciando el modelo…")
        self.assertEqual(assistant_activity({}, "En espera", True, True, False), "Lista para conversar")
        self.assertEqual(assistant_activity({"MT5"}, "En espera", True, True, False), "Leyendo datos de MT5…")
        self.assertEqual(assistant_activity({"auto-XAUUSDm"}, "En espera", True, True, False), "Analizando mercados…")
        self.assertEqual(assistant_activity({"call", "MT5"}, "Escuchando", True, True, False), "Escuchando tu voz…")
        self.assertEqual(assistant_activity({}, "En espera", True, False, True), "Revisar motor en IA y voz")
    def test_connection(self):
        class API:
            def initialize(self,*args,**kwargs):self.args=args;self.kwargs=kwargs;return True
        api=API()
        try:
            configure_terminal("");self.assertTrue(initialize(api));self.assertEqual(api.args,())
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"terminal64.exe";p.touch();configure_terminal(str(p));self.assertTrue(initialize(api));self.assertEqual(api.args,(str(p.resolve()),))
        finally:configure_terminal("")

