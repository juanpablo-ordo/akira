"""Desktop integration without a brokerage session, network or desktop access."""
import tempfile
import time
import unittest
from unittest.mock import patch
from threading import Event
from settings import DEFAULT,load_config,desktop_release_config
from research import ContextWorker
from live_markets import CHANNELS
from public_media import next_item,failure,observations,work
from studio_guidance import bands,fresh_answer
NOW=1800000000
URL='https://www.youtube.com/watch?v=AbCdEfg1234'
def item(i=0):
    return dict(name=CHANNELS[i][0],url=URL[:-1]+str(i),status='live',checked=NOW)

class Auto(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg=desktop_release_config(load_config(DEFAULT))
        self.w=ContextWorker(self.cfg,tmp.name,lambda:NOW)
        self.addCleanup(self.w.close)
        self.w.sources={'directos':dict(updated=NOW,data=dict(rows=[item(),item(1)]))}

    def test_automatic_and_disabled_after_migration(self):
        self.assertIn('multimedia',self.w.jobs_for({},self.w.sources))
        self.cfg['research']['youtube']=False
        self.w.cfg=desktop_release_config(load_config(self.cfg))
        self.assertNotIn('multimedia',self.w.jobs_for({},self.w.sources))

    def test_background_to_order_evidence(self):
        from execution_review import facts
        with patch('public_media.inspect_live',return_value={'body':'Euforia en Bitcoin. Retest de ruptura.','audio_samples':1}):
            first=self.w.jobs_for({},self.w.sources)['multimedia'][1]()
            self.w.sources['multimedia']=dict(updated=NOW,data=first)
            self.assertEqual(next_item(self.w.sources,NOW),item(1))
            second=self.w.jobs_for({},self.w.sources)['multimedia'][1]()
        self.assertIn('ORDERLY_BREAKOUT',second['rows'][0]['proposed'])
        self.w.sources['multimedia']=dict(updated=NOW,data=second)
        ctx=self.w.read()
        self.assertEqual(len(ctx['crowd']['BTC']),2)
        receipt=facts(dict(symbol='BTCUSDm'),dict(updated=NOW,research=ctx))
        self.assertEqual(receipt['context.crowding_mentions'],2)
        self.assertNotIn('XAU',ctx['crowd'])
        self.assertFalse(ctx['strategy_lab']['adaptation'].get('policies'))
        self.assertIsNone(next_item(self.w.sources,NOW))
        self.w.cfg['research']['youtube']=False
        self.assertFalse(self.w.read()['crowd'])

    def test_no_learning_from_repeat_or_stale(self):
        study=self.w.strategy_lab.adaptation
        a=observations(item(),'BTC retest',NOW)
        b=observations(item(1),'BTC retest',NOW-600)
        self.assertFalse(study.ingest_broadcasts([a,a,b]))
        self.assertFalse(study.ingest_broadcasts([a,dict(b,url=a['url'],observed=NOW)]))

    def test_throttle_and_redaction(self):
        with patch('public_media.inspect_live',side_effect=RuntimeError('HTTP 429 token=SECRET')):
            data=work(self.w,item(),{})
        self.assertNotIn('SECRET',str(data))
        self.assertEqual(data['rows'][0]['code'],'RATE_LIMITED')
        self.w.sources['multimedia']=dict(updated=NOW,data=data)
        self.assertIsNone(next_item(self.w.sources,NOW))
        self.assertEqual(failure(Exception('Requested format is not available'))[0],'FORMAT')

    def test_archive_is_not_live_sentiment(self):
        self.w.sources={'youtube':dict(data={'rows':[{'url':URL,'status':'metadata_only'}]})}
        with patch('media_review.inspect',return_value=dict(body='Oro con pánico',audio_samples=1)) as inspect:
            row=self.w.jobs_for({},self.w.sources)['multimedia'][1]()['rows'][0]
        self.assertTrue(inspect.called)
        self.assertFalse(row['live'])
        self.assertFalse(row['cues'])

    def test_invalid_tab_never_opens(self):
        from broadcast_window import watch
        with patch('broadcast_window.webbrowser.open_new') as opening:
            with self.assertRaises(ValueError):watch(dict(item(),url='file:///x'),'.',{},Event(),opening)
            opening.assert_not_called()

    def test_voice_uses_supplied_snapshot_without_window(self):
        from studio_controller import StudioController
        view=dict(connected=True,symbols={'BTCUSDm':dict(quote_time=time.time(),bid=100,ask=101)})
        self.assertIn('100.00',StudioController.call_operation(object(),'Precio BTC',view))

    def test_new_year(self):
        from economic_calendar import html_releases
        html='<h2>Year 2027</h2><tr><td>January 28</td><td>8:30 AM</td><td>N ews</td><td>GDP (Advance Estimate)</td></tr>'
        event,=html_releases('BEA',html)
        self.assertTrue(event['high'])
        self.assertEqual(time.gmtime(event['scheduled']).tm_hour,13)

    def test_stale_market_data(self):
        view=dict(connected=True,symbols={'BTCUSDm':dict(quote_time=NOW,bid=100,ask=101)})
        self.assertIn('100.00',fresh_answer('Precio BTC',view,NOW))
        self.assertNotIn('100.00',fresh_answer('Precio BTC',view,NOW+19))
        self.assertIsNone(fresh_answer('Abre compra BTC a precio de mercado',view,NOW))
        source={'status':'ESTIMATED','bands':[dict(low=1,high=2,current_intensity=70),dict(low=2,high=1,current_intensity=50)]}
        self.assertEqual(bands(source,'current_intensity'),((1,2,70),))
        self.assertFalse(bands(source,'current_intensity',True))

class Interface(unittest.TestCase):
    def test_authentication_prompts_only_for_tab_and_never_starts_on_dismiss(self):
        from PySide6.QtWidgets import QApplication
        from desktop_qt import StudioWindow
        from live_panel import suggest
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w=StudioWindow(folder,preview=True,start_actor=False)
            try:
                now=time.time()
                w.controller.cfg['research']['youtube']=True
                w.controller.cfg['extensions']['youtube']['enabled']=True
                w.controller.view=dict(research=dict(directos=dict(rows=[dict(item(),checked=now)]),
                    multimedia=dict(rows=[dict(url=item()['url'],code='AUTH_REQUIRED',observed=now)])))
                with patch.object(w.controller,'preview',False),patch('live_panel.open_panel') as opening:
                    suggest(w,w.controller.view)
                    self.assertIn('sesión',w._tab_permission.text())
                    w._tab_permission.reject()
                    app.processEvents()
                    opening.assert_not_called()
                    self.assertNotEqual(w.page_index,5)
            finally:
                w.close()
                app.processEvents()

    def test_controls(self):
        from PySide6.QtWidgets import QApplication,QToolButton
        from desktop_qt import StudioWindow
        from portal_editor import pin
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w=StudioWindow(folder,preview=True,start_actor=False)
            try:
                w.show()
                w.open_settings(1)
                app.processEvents()
                s=w.settings_panel
                self.assertFalse([key for key in s.risk_paths if not s.fields[key][0].toolTip()])
                widget=s.fields['management.trail_atr'][0]
                before=widget.value()
                up=next(b for b in s.findChildren(QToolButton) if b.accessibleName()=='Aumentar · Distancia de trailing (ATR)')
                up.click()
                self.assertGreater(widget.value(),before)
                w.navigate(1)
                key='entry-settings'
                pin(w,key,w._portal_buttons[key],[.3,.6])
                w._pins[key].click()
                self.assertEqual(w.page_index,6)
                self.assertEqual(s.tabs.currentIndex(),0)
                w._pins[key].remove()
                w.navigate(4)
                w.review_discovered_video()
                self.assertTrue(w.live_panel.history.isVisible())
                self.assertEqual(w.page_index,4)
                w.live_panel.close()
                for texture in ('Circuitos','Escamas','Ondas'):
                    w.apply_visual(dict(w.cfg['studio'],panel_texture=texture))
                    self.assertFalse(w.grab().isNull())
            finally:
                w.close()
                app.processEvents()
