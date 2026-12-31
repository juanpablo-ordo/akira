"""Regression scenarios from the December desktop walkthrough. No real trades."""
from unittest import TestCase
from unittest.mock import patch
import tempfile,time
from settings import DEFAULT,desktop_release_config,load_config
from studio_guidance import fresh_answer,operation_status
from public_media import observations,confirmations,asset_patterns
from tactical_context import contrast
from tests.fixtures import PendingCase
from tests.test_akira_110 import item,NOW
from strategy_adaptation import StrategyAdaptation

class Context(TestCase):
    def test_language_and_mixed_assets(self):
        self.assertIn('VOLUME',asset_patterns('ビットコイン 出来高')['BTC'])
        self.assertIn('PULLBACK',asset_patterns('सोना पुलबैक')['XAU'])
        self.assertFalse(asset_patterns('BTC y oro con volumen'))
        self.assertFalse(asset_patterns('sin ruptura de bitcoin'))

    def test_two_assets_do_not_validate_each_other(self):
        a=observations(item(),'BTC breakout',NOW)
        b=observations(item(1),'Oro ruptura',NOW)
        self.assertFalse(confirmations([a,b],NOW))
        self.assertFalse(confirmations([a,dict(a,name=b['name'])],NOW))
        with tempfile.TemporaryDirectory() as root:
            lab=StrategyAdaptation(root,load_config(DEFAULT),lambda:NOW)
            self.assertFalse(lab.ingest_broadcasts([a,b]))
            c=observations(item(2),'BTC ruptura',NOW)
            self.assertEqual(lab.ingest_broadcasts([a,c]),['ORDERLY_BREAKOUT'])
            self.assertFalse(lab.ingest_broadcasts([a,c]))
            self.assertFalse(confirmations([a,c],NOW+600))
            frames={'M15':dict(rsi=55,volume_ratio=1.5),'H1':dict(trend=.45)}
            row=dict(frames=frames,scenario_book=[dict(entry=150,side=1,kind='STOP')],
                     runner=dict(plan=dict(entry=149,side=-1)))
            checks=contrast('BTCUSDm',row,dict(broadcasts=[a,b,c]),NOW)
            self.assertEqual([r['passed'] for r in checks],[True,False])
            self.assertFalse(contrast('XAUUSDm',row,dict(broadcasts=[a,b,c]),NOW))

    def test_voice_chat_stale_or_cross_asset(self):
        btc=dict(bid=123,ask=125,quote_time=NOW,last_analysis_at=NOW,
                 scenario_book=[dict(side=1,entry=124,sl=120,tp=135,kind='LIMIT')])
        oro=dict(bid=960,ask=962,quote_time=NOW-30)
        view=dict(connected=True,symbols=dict(BTCUSDm=btc,XAUUSDm=oro),research=dict(events=[
            dict(title='Nuevo',published_utc=NOW-10,symbols=['BTCUSDm']),
            dict(title='Viejo',published_utc=NOW-2000,symbols=['BTCUSDm'])]))
        answer=fresh_answer('Resumen de bitcoin y oro',view,NOW)
        self.assertIn('Nuevo',answer)
        self.assertIn('123.00',answer)
        self.assertNotIn('960.00',answer)
        self.assertNotIn('Viejo',answer)
        self.assertIn('SL 120.00',fresh_answer('Dime las pendientes BTC',view,NOW))
        self.assertNotIn('SL 120.00',fresh_answer('Dime las pendientes BTC',view,NOW+16))
        self.assertIsNone(fresh_answer('Pon pendientes BTC',view,NOW))
        self.assertIsNone(fresh_answer('Dime el precio y compra BTC',view,NOW))

    def test_calendar_bulletin_across_year(self):
        from economic_calendar import bulletin_dates
        from datetime import datetime,timezone
        rows=list(bulletin_dates('<td>December 2026</td><td>Jan. 13, 2027</td> 08:30 AM','url','CPI'))
        self.assertEqual(rows[0]['scheduled'],datetime(2027,1,13,13,30,tzinfo=timezone.utc).timestamp())

    def test_calendar_network_failover(self):
        from economic_calendar import download
        from datetime import datetime,timezone,timedelta
        dt=datetime.now(timezone.utc)+timedelta(days=6)
        def simulated(url,**kw):
            if url.endswith('cpi.htm'):return (dt.strftime('%b. %d, %Y')+' 08:30 AM').encode()
            raise OSError('no primary calendar')
        with patch('studio059.research_hub.get',side_effect=simulated):
            self.assertTrue(download('BLS',dt.year)[0]['url'].endswith('cpi.htm'))

    def test_no_invalid_media(self):
        from broadcast_player import decode_clip
        for data in ('','data:video/webm;base64,ABC','data:image/png;base64,QQ=='):
            with self.assertRaises(ValueError):decode_clip(data)

class Execution(PendingCase,TestCase):
    def test_pause_still_calculates_runner(self):
        from engine import Engine
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        engine.warmup()
        engine.paused=True
        with patch('engine.runner_plan',return_value=(self.plan(),'simulated')):
            engine.step()
        self.assertTrue(engine.runner_views['BTCUSDm']['preview_only'])
        self.assertTrue(engine.runner_views['BTCUSDm']['plan']['sl'])
        self.assertFalse(self.api.sent)

    def test_shared_manual_reserve_explained_privately(self):
        view=dict(connected=True,portfolio_risk=dict(available_usd=0,currency='USD',
            rows=[dict(owned=False,reserved_usd=46.25)]))
        self.assertIn('46.25',operation_status(view,self.cfg,False))
        self.assertNotIn('46.25',operation_status(view,self.cfg,True))
        self.assertIn('manual',operation_status(view,self.cfg,True))

class Portal(TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        from desktop_qt import StudioWindow
        self.app=QApplication.instance() or QApplication([])
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.w=StudioWindow(folder.name,preview=True,start_actor=False)
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.app.processEvents)
        self.addCleanup(self.w.close)

    def test_console_and_moving_original_panels(self):
        from portal_editor import apply,compact
        w=self.w
        for shape in ('Alien','Visor'):
            compact(w,shape)
            self.app.processEvents()
            self.assertFalse(w.console.grab().isNull())
            w.console.back(4)
            self.assertEqual(w.page_index,4)
        w.navigate(0)
        state=dict(home=[['system','quick'],['resource','coverage','activity']],metrics=list(w.metrics))
        apply(w,dict(state,free=True))
        self.app.processEvents()
        self.assertEqual(len(w._windows),5)
        frame=w._windows['activity']
        frame.move(40,50)
        frame.persist()
        apply(w,state.copy())
        self.app.processEvents()
        self.assertTrue(w._home_cards['activity'][0].isVisible())
        apply(w,dict(state,free=True))
        self.assertEqual(w._windows['activity'].x(),40)

    def test_active_mode_and_arrows(self):
        from PySide6.QtWidgets import QToolButton
        from resource_optimizer import effective_desktop
        panel=self.w.settings_panel
        for tool in panel.findChildren(QToolButton):
            if tool.accessibleName().startswith(('Disminuir','Aumentar')):
                self.assertFalse(tool.icon().isNull())
        low=panel.fields['desktop.low_resource_mode'][0]
        low.setCurrentIndex(low.findData('ultra'))
        draft=desktop_release_config(load_config(panel.draft()))
        self.assertTrue(effective_desktop(draft['desktop'],{'ram_gb':64,'dedicated_gpu':True})['low_resource_active'])
        self.assertIn('runner.enabled',panel.fields)
        panel.fields['assistant.preload'][0].setChecked(False)
        self.assertFalse(panel.draft()['assistant']['local_runtime_start_on_launch'])

    def test_heatmap_both_pages_and_expiry(self):
        w=self.w
        info=dict(liquidity_heatmap=dict(status='ESTIMATED',bands=[dict(low=10,high=20,current_intensity=80,historical_intensity=45)]),
                  freshness={'M15':dict(ready=True)})
        view=dict(connected=True,symbols={'BTCUSDm':info})
        w.controller.view=view
        w.render(view)
        chart=w.home_markets['BTCUSDm'][2]
        self.assertEqual(chart.plot.liquidity,((10,20,80),))
        w.navigate(3)
        w.heatmap_scope.setCurrentText('Histórico')
        self.assertEqual(w.analysis_widgets['BTCUSDm'][2].plot.liquidity,((10,20,45),))
        info['freshness']['M15']['ready']=False
        w.navigate(0)
        self.assertFalse(chart.plot.liquidity)

class Integration(TestCase):
    def test_scoped_neural_receipt_is_numeric_and_expires(self):
        from execution_review import facts
        samples=[observations(item(n),'Bitcoin retest. BTC euforia',NOW) for n in (0,1)]
        snapshot=dict(updated=NOW,research=dict(broadcasts=samples))
        result=facts(dict(symbol='BTCUSDm'),snapshot)
        self.assertEqual(result['context.mentions_ORDERLY_BREAKOUT'],2)
        self.assertEqual(result['context.crowding_mentions'],2)
        self.assertNotIn(samples[0]['name'],str(result))
        self.assertFalse(facts(dict(symbol='XAUUSDm'),snapshot))
        self.assertFalse(facts(dict(symbol='BTCUSDm'),dict(snapshot,updated=NOW+600)))

    def test_no_false_crowding(self):
        from live_markets import classify
        self.assertFalse(any(classify('BTC sin euforia. No hay pánico en oro.').values()))
        self.assertFalse(any(classify('Bitcoin y oro con euforia').values()))

    def test_public_error_does_not_disable_other_streams(self):
        from public_media import work,next_item
        from research import ContextWorker
        with tempfile.TemporaryDirectory() as folder:
            worker=ContextWorker(desktop_release_config(load_config(DEFAULT)),folder,lambda:NOW)
            try:
                with patch('public_media.inspect_live',side_effect=RuntimeError('Sign in required')):
                    data=work(worker,item(),{})
                self.assertEqual(data['rows'][0]['code'],'AUTH_REQUIRED')
                sources=dict(multimedia=dict(data=data),directos=dict(data=dict(rows=[item(),item(1)])))
                self.assertEqual(next_item(sources,NOW),item(1))
            finally:worker.close()

    def test_verified_transport(self):
        from youtube_support import options
        with patch.dict('os.environ',SSL_CERT_FILE='/test/system-ca.pem'):
            result=options()
        self.assertFalse(result.get('nocheckcertificate'))
        self.assertIn('no-certifi',result['compat_opts'])

    def test_recording_without_streams_page(self):
        from contextlib import nullcontext
        from unittest.mock import Mock
        from live_markets import CHANNELS,probe
        from public_media import next_item
        name,_,identifier=CHANNELS[1]
        api=Mock()
        api.extract_info.side_effect=[RuntimeError('This channel does not have a streams tab'),
            dict(channel_id=identifier,entries=[dict(title='BTC',id='12345678901')])]
        row=probe(name,lambda **kw:nullcontext(api))
        self.assertEqual(row['status'],'recorded')
        available=next_item(dict(directos=dict(data=dict(rows=[dict(row,checked=NOW)]))),NOW)
        self.assertEqual(available['name'],name)
        self.assertFalse(observations(available,'BTC pánico',NOW)['cues'])

    def test_streaming_cannot_fill_queue(self):
        from studio_controller import StudioController
        with tempfile.TemporaryDirectory() as folder:
            c=StudioController(folder,preview=True,start_actor=False)
            try:
                for i in range(2000):c.emit('chat_progress',dict(stage='RESPONDIENDO',detail=str(i)))
                progress=[r for r in c.poll() if r['kind']=='chat_progress']
                self.assertEqual(len(progress),1)
                self.assertEqual(progress[0]['data']['detail'],'1999')
                c.emit('chat_progress',dict(stage='RESPONDIENDO',detail='partial'))
                c.emit('chat_reply',dict(text='done'))
                self.assertEqual([e['kind'] for e in c.poll() if e['kind'].startswith('chat_')],['chat_reply'])
            finally:c.close()
