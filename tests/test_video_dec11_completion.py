"""Regression cases for the complete Dec 11 video. No live account or audio."""
import copy
import tempfile
import threading
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from tests.fixtures import PendingCase


class ConfirmedClose(PendingCase, unittest.TestCase):
    def position(self,magic=None):
        from execution import OWN_PENDING
        q=self.g.quote('BTCUSDm')
        return self.api.add_position('BTCUSDm',side=0,entry=q.ask,sl=q.ask-100,
                                     tp=q.ask+200,magic=OWN_PENDING if magic is None else magic)

    def test_owned_pending_fill_can_be_closed_once_and_external_ticket_cannot(self):
        from execution import Blocked
        p=self.position();expected=self.g.fingerprint(p,'position')
        self.assertTrue(self.g.close_owned_position(expected))
        self.g.reconcile(self.g.snapshot())
        self.assertFalse(self.g.close_owned_position(expected))
        self.assertEqual(len(self.api.sent),1)
        external=self.position(magic=0)
        with self.assertRaises(Blocked):self.g.close_owned_position(self.g.fingerprint(external,'position'))
        self.assertEqual(len(self.api.sent),1)

    def test_changed_volume_wrong_account_and_broker_rejection_do_not_send(self):
        from execution import Blocked
        p=self.position();expected=self.g.fingerprint(p,'position');p.volume+=.01
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        self.assertFalse(self.api.sent)
        expected=self.g.fingerprint(p,'position');self.api.fail_check=10016
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        self.assertFalse(self.api.sent)
        self.api.fail_check=0;self.api.account.login+=1
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        self.assertFalse(self.api.sent)

    def test_lost_ack_and_partial_close_do_not_repeat_original_volume(self):
        from execution import Blocked
        p=self.position();expected=self.g.fingerprint(p,'position')
        self.api.no_effect=True;self.api.drop_ack=True
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        self.assertEqual(len(self.api.sent),1)

    def test_partial_close_requires_a_new_confirmation_for_remaining_volume(self):
        from execution import Blocked
        p=self.position();expected=self.g.fingerprint(p,'position');self.api.partial_close=True
        self.g.close_owned_position(expected);self.g.reconcile(self.g.snapshot())
        self.assertLess(p.volume,expected['volume'])
        with self.assertRaises(Blocked):self.g.close_owned_position(expected)
        self.assertEqual(len(self.api.sent),1)

    def test_command_requires_explicit_confirmation_and_current_revision(self):
        from engine import Engine
        engine=NS(g=self.g,settings_revision=4)
        row=self.g.fingerprint(self.position(),'position')
        command={'action':'close_owned_positions','positions':[row]}
        self.assertFalse(Engine.handle_command(engine,command)['ok'])
        command.update(confirmed=True,action_account=[123,'TEST'],action_revision=3)
        self.assertFalse(Engine.handle_command(engine,command)['ok'])
        self.assertFalse(self.api.sent)
        command['action_revision']=4
        self.assertTrue(Engine.handle_command(engine,command)['accepted'])
        self.assertEqual(len(self.api.sent),1)


class NeuralControls(unittest.TestCase):
    def session(self,root,language=None):
        from integrated_voice import NeuralSession
        def engine(*_):return NS(input_id='',output_id='',last_language='es-ES',stop=Mock(),speak=Mock())
        with patch('integrated_voice.SpeechEngine',side_effect=engine):
            return NeuralSession(root,lambda _:None,{'language':language},
                                 {'id':'es-ES-AlvaroNeural','installed':True,'engine':'azure'})

    def test_auto_language_and_live_named_devices_work(self):
        with tempfile.TemporaryDirectory() as root:
            s=self.session(root)
            self.assertEqual(s.input_language,'AUTO')
            s.configure_audio(input_device='mic-2',output_device='speaker-2',language='en',rate=180,volume=.5)
            self.assertEqual((s.input_language,s.language),('en-US','en-US'))
            self.assertEqual((s.listener.input_id,s.speaker.output_id),('mic-2','speaker-2'))
            s.listener.stop.assert_called_once();s.speaker.stop.assert_called_once()
            s.stop()

    def test_selected_neural_voice_is_used_and_cancelled_epoch_never_speaks(self):
        with tempfile.TemporaryDirectory() as root:
            s=self.session(root,'es')
            s.speak('Hola')
            for thread in s._threads:thread.join(2)
            self.assertEqual(s.speaker.speak.call_args.args[2],'es-ES-AlvaroNeural')
            epoch=s._speech_epoch;s.interrupt();s.speak('No reproducir',expected_epoch=epoch)
            self.assertEqual(s.speaker.speak.call_count,1)
            s.stop()

    def test_recognition_error_ends_session_instead_of_leaving_active_button(self):
        with tempfile.TemporaryDirectory() as root:
            s=self.session(root,'es');s.listener.listen=Mock(side_effect=RuntimeError('Disconnected'))
            s._run()
            self.assertTrue(s.stop_event.is_set());self.assertFalse(s.started)

    def test_cancelled_audio_cannot_rearm_the_backend_after_stop(self):
        from studio059.speech_engine import SpeechEngine
        engine=SpeechEngine();engine.stop()
        self.assertFalse(engine._begin(object(),'speak',cancelled=lambda:True))
        self.assertFalse(engine.busy);self.assertIsNone(engine.active)
        self.assertTrue(engine.cancel.is_set())


class WindowsDependencyLock(unittest.TestCase):
    def test_every_pinned_archive_has_a_complete_sha256(self):
        import re
        from pathlib import Path
        rows=(Path(__file__).resolve().parents[1]/'requirements-windows-x64.lock').read_text().splitlines()
        packages=set()
        for line in rows:
            if not line.strip() or line.startswith('#'):continue
            match=re.fullmatch(r'([A-Za-z0-9_.-]+)==[^\s]+ --hash=sha256:([0-9a-f]{64})',line)
            self.assertIsNotNone(match,line)
            name=match[1].casefold().replace('_','-')
            self.assertNotIn(name,packages);packages.add(name)


class IntegratedChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_all_panels_share_time_and_zoom_with_exact_actor_values(self):
        from studio_widgets import CandleChart
        import math
        chart=CandleChart();chart.resize(1000,600);chart.plot_frame='M30';chart.set_mode('Completo')
        bars=[{'time':1800*i,'open':100+i*.2,'high':102+i*.2,'low':98+i*.2,
               'close':100+i*.2+math.sin(i),'volume':100+i} for i in range(240)]
        try:
            chart.set_data(bars,{'MT5 #1 · SL':90,'MT5 #1 · TP':170},
                           {'EMA 200':[100+i*.1 for i in range(240)]},
                           {'rsi14':48.,'macd':-.4,'atr14':3.5})
            chart.show();self.app.processEvents();self.assertFalse(chart.grab().isNull())
            self.assertEqual(chart.plot.overrides['EMA 200'][-1],123.9)
            for key,expected in (('rsi14',48.),('macd',-.4),('atr14',3.5)):
                pane=chart.indicator_plots[key]
                self.assertEqual(pane.overrides[key][-1],expected)
                self.assertEqual(pane.bars[-1].opened,chart.plot.bars[-1].opened)
                self.assertEqual(pane.visible_bars,chart.plot.visible_bars)
                self.assertEqual(pane.axis_width,chart.plot.axis_width)
            self.assertEqual(sum(p.height() for p in [chart.plot,*chart.indicator_plots.values()]),600)
        finally:chart.close()

    def test_oscillators_match_classic_engine_and_scenarios_show_sl_tp(self):
        from chart_indicators import oscillator_series,order_levels
        from strategy import Bar,frame
        import math
        bars=[Bar(i*900,100+i*.2,102+i*.2,98+i*.2,100+i*.2+math.sin(i),100) for i in range(90)]
        f=frame('M15',bars);curves=oscillator_series(tuple((b.open,b.high,b.low,b.close) for b in bars))
        for key,value in (('rsi14',f.rsi),('macd',f.macd_hist),('atr14',f.atr)):
            self.assertAlmostEqual(curves[key][-1],value)
        levels=order_levels({'scenario_book':[{'entry':100,'sl':95,'tp':110,'side':1,'kind':'LIMIT'}]},[],'BTCUSDm')
        self.assertEqual(set(levels.values()),{95,100,110})

    def test_neural_dialog_lists_only_compatible_languages_and_keeps_local_routes(self):
        from desktop_qt import StudioWindow
        with tempfile.TemporaryDirectory() as root:
            w=StudioWindow(root,preview=True,start_actor=False)
            try:
                w.cfg['studio']['call_backend']='azure'
                w.cfg['studio']['azure_input']='mic-saved'
                original=copy.deepcopy(w.cfg['voice'])
                data={'voices':[{'id':'es-ES-ElviraNeural','name':'Elvira','language':'es-ES','engine':'azure','installed':True}],
                      'devices':{'inputs':[{'id':'mic-saved','name':'Microphone'}],'outputs':[]}}
                with patch('integrated_voice.inventory',return_value=data):w.open_call()
                self.app.processEvents()
                self.assertEqual({w.voice_language.itemData(i) for i in range(w.voice_language.count())},{'es','en','zh','auto'})
                self.assertEqual(w.voice_input.currentData(),'mic-saved')
                with patch.object(w.controller,'save') as save:
                    w.save_call_audio();draft=save.call_args.args[0]
                self.assertEqual(draft['voice']['input_device'],original['input_device'])
                self.assertEqual(draft['studio']['azure_voice'],'es-ES-ElviraNeural')
            finally:w.close();self.app.processEvents()


if __name__=='__main__':unittest.main()
