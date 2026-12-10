import tempfile
import unittest
from types import SimpleNamespace as S
from unittest.mock import Mock

import numpy as np

from akira.bar_history import ClosedHistory
from akira.connected_assistant import connected_answer
from akira.core import Core
from akira.demo import DemoGateway, MAGIC
from akira.manual_close import close_confirmed
from akira.pcm import MicrophonePCM, speaker_pcm
from akira.store import Store
from test_protection_integration import ProtectionBroker


class StudioRegression(unittest.TestCase):
    def test_audio_chunks_match_48k_and_44100_stereo(self):
        for rate in (44100,48000):
            t=np.arange(rate)/rate
            source=(.4*np.sin(2*np.pi*440*t)).astype("<f4")
            blob=np.repeat(source,2).tobytes()
            reader=MicrophonePCM(rate,2,"Float")
            chunks=b"".join(reader.feed(blob[p:p+773]) for p in range(0,len(blob),773))
            full=MicrophonePCM(rate,2,"Float").feed(blob)
            self.assertEqual(len(full),32000)
            self.assertLessEqual(np.max(np.abs(np.frombuffer(full,"<i2").astype(int)-np.frombuffer(chunks,"<i2"))),1)
            stereo=np.frombuffer(speaker_pcm(full,rate,2,"Float"),"<f4").reshape(-1,2)
            self.assertEqual(len(stereo),rate)
            self.assertTrue(np.array_equal(stereo[:,0],stereo[:,1]))
            self.assertGreater(np.corrcoef(source,stereo[:,0])[0,1],.99)

    def test_general_conversation_keeps_memory_but_omits_market_context(self):
        generate=Mock(return_value="Tokio")
        self.assertEqual(connected_answer("¿Cuál es la capital de Japón?",{"account":{"balance":300},"memory":"Me gusta Japón"},"test",generate=generate),"Tokio")
        self.assertNotIn("account",generate.call_args.args[1])
        self.assertIn("memory",generate.call_args.args[1])

    def test_candles_reuse_only_matching_bar_and_account(self):
        api=Mock(TIMEFRAME_M15=15)
        records=[dict(time=900*n,open=4,high=6,low=2,close=5,tick_volume=100) for n in range(1,4)]
        api.copy_rates_from_pos.side_effect=lambda symbol,frame,start,count:records[-count:]
        cache=ClosedHistory();cache.select_account((1,"first"))
        first=cache.read(api,"BTCUSDm","M15",4000,3)
        self.assertIs(cache.read(api,"BTCUSDm","M15",4000,3),first)
        self.assertEqual(api.copy_rates_from_pos.call_args.args[-1],1)
        records[-1]["close"]=5.5
        self.assertEqual(cache.read(api,"BTCUSDm","M15",4000,3)[-1].c,5.5)
        cache.select_account((2,"second"))
        self.assertEqual(cache.rows,{})
        api.copy_rates_from_pos.side_effect=lambda *args:None
        self.assertEqual(cache.read(api,"BTCUSDm","M15",4000,3),[])


class ManualCloses(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.store=Store(tmp.name);self.b=ProtectionBroker()
        self.g=DemoGateway(Core(),self.store,self.b);self.identity=(123,"FAKE","DEMO")
        self.g.arm(self.identity)
        self.pos=S(symbol="BTCUSDm",ticket=42,identifier=42,magic=MAGIC,comment="AKunique",type=0,volume=.01)
        self.b.positions=[self.pos]
        self.s={42:{"symbol":"BTCUSDm","side":0,"identifier":42,"volume":.01}}
        self.store.event("demo_intent",{"id":"unique","account":[123,"FAKE"],"request":{"symbol":"BTCUSDm","comment":"AKunique"},"symbol":"BTCUSDm"})
        self.store.event("demo_result",{"id":"unique","account":[123,"FAKE"],"code":"DEMO_BROKER_ACCEPTED","order":41,"deal":43})

    def close(self):
        return close_confirmed(self.g,self.identity,self.s,self.g.authorization)

    def test_confirmed_close_is_for_exact_position_and_cannot_repeat(self):
        def fill(req):
            self.b.sent.append(req);return S(retcode=self.b.TRADE_RETCODE_DONE,order=5,deal=6,volume=.01)
        self.b.order_send=fill
        self.assertIn("confirmado",self.close()[0])
        self.assertEqual((self.b.sent[0]["position"],self.b.sent[0]["type"],self.b.sent[0]["volume"]),(42,self.b.ORDER_TYPE_SELL,.01))
        self.assertIn("Ya se envió",self.close()[0]);self.assertEqual(len(self.b.sent),1)

    def test_refuses_foreign_mixed_and_changed_positions(self):
        self.pos.magic=0;self.close();self.pos.magic=MAGIC
        self.pos.volume=.02;self.close();self.pos.volume=.01
        self.b.history_deals_get=lambda **kwargs:(S(entry=0,order=117,volume=.01),)
        self.close();self.assertFalse(self.b.sent)

    def test_unknown_close_prevents_repeat(self):
        self.b.next_result="unknown"
        self.assertIn("Sin confirmación",self.close()[0]);self.assertTrue(self.g.uncertain)
        with self.assertRaises(RuntimeError):self.close()
        self.assertEqual(len(self.b.sent),1)

    def test_cancelled_permission_is_never_used(self):
        self.g.invalidate_entries()
        with self.assertRaises(RuntimeError):self.close()
        self.assertFalse(self.b.sent)

