import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from assistant_controls import AssistantControls
from execution import OWN_PENDING
from position_manager import PositionManager
from tests.fixtures import PendingCase


class StopDiscrepancy(PendingCase,unittest.TestCase):
    def case(self,side):
        entry,initial,live = 3606.891,3606.891-side*9.278,3606.891-side*13.807
        symbol='XAUUSDm'
        p=self.api.add_position(symbol,side=0 if side==1 else 1,entry=entry,sl=initial,
                                tp=entry+side*31.699,magic=OWN_PENDING)
        self.g.register_position(p,{'side':side,'sl':initial,'tp':p.tp,'lane':'PENDING'})
        p.sl=live
        self.cfg['management'].update(breakeven_at_r=100,trail_at_r=100,trail_atr=100)
        self.api.set_quote(symbol,entry,fill=False)
        return p,initial,PositionManager(self.g,SimpleNamespace(caches={}))

    def test_recover_original_on_either_side_with_extreme_thresholds(self):
        for side in (1,-1):
            p,initial,manager=self.case(side)
            manager.step(self.g.snapshot())
            self.g.reconcile(self.g.snapshot())
            self.assertAlmostEqual(p.sl,initial,delta=self.api.infos[p.symbol].trade_tick_size)
            self.assertEqual(self.api.sent[-1]['position'],p.ticket)
            self.assertEqual(self.api.sent[-1]['tp'],p.tp)
            self.api.positions.remove(p)

    def test_crossed_stop_records_discrepancy_without_closing_or_moving_levels(self):
        p,initial,manager=self.case(-1)
        self.api.set_quote(p.symbol,initial+1,fill=False)
        manager.step(self.g.snapshot())
        self.assertFalse(self.api.sent)
        evidence=self.g.journal.data['positions'][str(p.ticket)]['stop_discrepancy']
        self.assertFalse(evidence['reachable'])
        self.api.set_quote(p.symbol,p.price_open,fill=False)
        manager.step(self.g.snapshot())
        self.assertAlmostEqual(p.sl,initial,delta=self.api.infos[p.symbol].trade_tick_size)


class ConfirmedControls(unittest.TestCase):
    def setUp(self):
        self.control=AssistantControls()
        self.owner=SimpleNamespace(view={'account':{'login':20,'server':'demo'},'configuration':{'revision':1}},
                                   bridge=Mock(connected=True))
        self.owner.bridge.request.return_value={'ok':True}
    def test_confirm_once_in_same_channel(self):
        self.assertIn('45 segundos',self.control.reply(self.owner,'pausa nuevas entradas','call:a'))
        self.assertIn('ninguna',self.control.reply(self.owner,'confirmo la acción','chat:a'))
        self.assertIn('pausadas',self.control.reply(self.owner,'confirmo la acción','call:a'))
        self.assertIn('ninguna',self.control.reply(self.owner,'confirmo la acción','call:a'))
        self.owner.bridge.request.assert_called_once_with({'action':'pause','paused':True,'action_account':(20,'demo'),'action_revision':1})
    def test_changed_identity_and_quoted_commands_do_not_execute(self):
        self.assertIsNone(self.control.reply(self.owner,'¿Qué significa pausa nuevas entradas?','c'))
        self.control.reply(self.owner,'pausa nuevas entradas','c')
        self.owner.view['account']['login']=21
        self.assertIn('Cambió',self.control.reply(self.owner,'confirmo la acción','c'))
        self.owner.bridge.request.assert_not_called()

class LosingLimitReentry(unittest.TestCase):
    def test_countertrend_gold_reentry_waits_for_new_directional_close(self):
        from trade_quality_gate import evaluate
        loss={'symbol':'XAUUSDm','side':-1,'pnl':-13.81,'closed_at':600,'position_id':'first','strategy_id':'PENDIENTE_RETROCESO'}
        plan={'symbol':'XAUUSDm','side':-1,'lane':'PENDING','kind':'LIMIT','entry':3623.467,'sl':3639.477}
        previous={'time':1500,'open':3627,'high':3630,'low':3621,'close':3625}
        current={'time':1800,'open':3624,'high':3626,'low':3618,'close':3620}
        m5={'trend':.2,'atr':4,'bars':[previous,current]}
        frames={'M5':m5,'H4':{'trend':.3},'M15':{'bars':[{'time':900}]}}
        def check(symbol='XAUUSDm'):
            result=evaluate({**plan,'symbol':symbol},frames,[loss],2100,strict=False,review_reentry=True)
            return [c['passed'] for c in result['checks'] if c['name']=='Reentrada LIMIT con H4 contrario']
        self.assertEqual(check(),[False])
        self.assertEqual(check('BTCUSDm'),[])
        m5['trend']=-.2
        self.assertEqual(check(),[True])
        current['time']=2100
        self.assertEqual(check(),[False])


class DuplexAudio(unittest.TestCase):
    def test_delayed_attenuated_echo_and_independent_near_speech(self):
        import numpy as np
        from voice_session import PlaybackEcho
        echo=PlaybackEcho()
        rng=np.random.default_rng(15)
        source=rng.normal(0,.13,4800).astype('float32')
        pcm=(source*32767).astype('int16').tobytes()
        echo.remember(pcm,'int16',16000,1)
        echo_only=source[400:2000]*.4
        self.assertEqual(echo.interruption(echo_only),[])
        near=rng.normal(0,.16,1600).astype('float32')+echo_only
        self.assertEqual(echo.interruption(near),[])
        self.assertEqual(len(echo.interruption(near)),2)
