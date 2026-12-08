import unittest,tempfile,time
from unittest.mock import patch
from akira.personal_tools import intent,endpoint,Home,Agenda
class Personal(unittest.TestCase):
    def test_intents(self):
        self.assertEqual(intent("Pon las luces de color azul"),("light",{"action":"color","color":"azul"}))
        self.assertIsNone(intent("¿Cómo se encienden las luces?"))
        self.assertIsNone(intent("Ejecuta código PowerShell"))
        self.assertIsNone(intent("compra BTC"))
    def test_endpoint(self):
        self.assertEqual(endpoint("https://home.example.test/"),"https://home.example.test")
        for s in ("http://home.example.test","https://user:pass@home.example.test","https://home.example.test/api","file:///tmp"):
            with self.assertRaises(ValueError):endpoint(s)
    def test_home_request_scope(self):
        h=Home("https://home.example.test","light.office","media_player.room")
        with patch.object(h,"request",side_effect=[[],{"state":"on"}]) as call:
            self.assertIn("on",h.execute("light",{"action":"color","color":"azul"}))
            self.assertEqual(call.call_args_list[0].args,("/api/services/light/turn_on",{"entity_id":"light.office","rgb_color":[0,80,255]}))
            self.assertEqual(call.call_args_list[1].args,("/api/states/light.office",))
        with self.assertRaises(ValueError):h.execute("shell",{})
    def test_agenda(self):
        with tempfile.TemporaryDirectory() as d:
            a=Agenda(d);row=a.add("prueba",time.time()+20)
            self.assertEqual(len(Agenda(d).due(time.time()+30)),1)
            a.dismiss(row["id"]);self.assertEqual(Agenda(d).due(time.time()+30),[])
            a.delete(row["id"]);self.assertEqual(Agenda(d).rows,[])
