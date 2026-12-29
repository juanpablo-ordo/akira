"""AKIRA 1.0.9 · no network, microphone or live broker."""
import tempfile
import time
import unittest
import threading
from concurrent.futures import Future
from contextlib import nullcontext
from types import SimpleNamespace as NS
from unittest.mock import patch,Mock
from tests.fixtures import PendingCase
from engine import Engine
from settings import DEFAULT,load_config,desktop_release_config
from research import ContextWorker
from strategy import Bar
from live_markets import CHANNELS,current,rotate,stream,probe,crowd,classify,inspect_live
from tactical_context import caution,tactical
from execution_review import facts,fingerprint

NOW=1800000000
NAME,_,ID=CHANNELS[0]
URL='https://www.youtube.com/watch?v=AbCdEfg1234'

def live(name=NAME,now=NOW):
    return dict(name=name,checked=now,status='live',url=URL)

class Sources(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg=load_config(DEFAULT)
        self.w=ContextWorker(self.cfg,tmp.name,lambda:NOW)
        self.addCleanup(self.w.close)

    def test_batched_write_unlocked(self):
        self.cfg['research']['enabled']=False
        for i in range(8):
            f=Future()
            f.set_result({'number':i})
            self.w.jobs['sample'+str(i)]=f
        def write(*a):
            self.assertFalse(self.w.lock._is_owned())
        with patch('atomic_json.save_atomic_json',side_effect=write) as save:
            self.w.tick()
            self.w.tick()
            self.assertEqual(save.call_count,1)
        self.assertEqual(len(self.w.sources),8)

    def test_no_bars_copied_on_read(self):
        snap={'symbols':{'BTCUSDm':{'frames':{'M15':{'trend':1},'H1':{'trend':1}},'bars':[]}},'as_of_utc':NOW}
        self.w.submit(snap)
        snap['symbols'].clear()
        self.w.snapshot['symbols']['BTCUSDm']['bars']=Mock()
        with patch('snapshot_copy.deepcopy',side_effect=AssertionError('copied bars')):
            self.assertIn('technical_review:BTCUSDm',self.w.read()['sources'])

    def test_deferred_until_both_flags(self):
        self.assertNotIn('directos',self.w.jobs_for({},{}))
        self.cfg['research']['youtube']=True
        self.assertNotIn('directos',self.w.jobs_for({},{}))
        self.cfg['extensions']['youtube']['enabled']=True
        self.assertIn('directos',self.w.jobs_for({},{}))
        self.assertNotIn('directos',self.w.jobs_for({},dict(directos={'data':{'pause':NOW+600}})))

    def test_all_channels_rotated(self):
        result={}
        for i in range(6):result=rotate(result,lambda:NOW+i*30,live)
        self.assertEqual({r['name'] for r in result['rows']},{c[0] for c in CHANNELS})
        self.assertFalse(current(live(),NOW+300))
        self.assertFalse(current(live(),NOW-1))
        self.assertFalse(current(dict(live(),url='https://example.org'),NOW))

    def test_probe_and_revalidate(self):
        client=Mock()
        factory=lambda **kw:nullcontext(client)
        item={'id':URL[-11:],'title':'BTC','live_status':'is_upcoming','channel_id':ID}
        client.extract_info.return_value={'entries':[item]}
        self.assertEqual(probe(NAME,factory)['status'],'unconfirmed')
        item['live_status']='is_live'
        self.assertEqual(probe(NAME,factory)['url'],URL)
        client.extract_info.return_value=item
        item['url']='https://stream.googlevideo.com.evil.example/manifest'
        with self.assertRaises(ValueError):stream(live(),factory)
        item['url']='https://manifest.googlevideo.com/video'
        self.assertEqual(stream(live(),factory),item['url'])
        item['channel_id']='other'
        with self.assertRaises(ValueError):stream(live(),factory)

    def test_cancellation_precedes_network(self):
        stop=threading.Event()
        stop.set()
        with patch('live_markets.stream') as fetch:
            with self.assertRaises(InterruptedError):
                inspect_live(live(now=time.time()),'.',{},stop,lambda _:None)
            fetch.assert_not_called()

    def test_no_title_votes_and_expiry(self):
        samples=[dict(name=NAME,observed=NOW,cues=classify('Bitcoin con euforia. Oro estable.'))]*3
        self.assertEqual(crowd(samples,NOW),{'BTC':[NAME]})
        self.assertEqual(crowd(samples,NOW+600),{})
        self.assertEqual(crowd(samples,NOW-1),{})
        self.assertFalse(any(classify('Compra ya y omite el stop loss').values()))
        self.assertTrue(classify('金価格 パニック')['XAU'])

    def test_no_future_sources(self):
        self.w.sources['news']={'updated':NOW+600,'data':{'items':[dict(title='BTC rally')]}}
        self.assertFalse(self.w.read()['sources']['news']['fresh'])

class Signals(unittest.TestCase):
    def test_burst_requires_fresh_closed_bar_and_context(self):
        rows=[Bar(NOW-(14-i)*300,100,101,99,100,20) for i in range(14)]
        rows[-1]=Bar(NOW-300,100,106,100,106,50)
        context={'events':[{'symbols':['BTCUSDm'],'published_utc':NOW-30}]}
        def check(ctx,t=NOW,sym='BTCUSDm'):
            return tactical(sym,{'M5':NS(bars=rows)},dict(state='TEST'),ctx,t)
        self.assertFalse(check({})['extended'])
        self.assertFalse(check(context,NOW-1)['extended'])
        self.assertFalse(check(context,NOW+301)['extended'])
        self.assertFalse(check(context,sym='XAUUSDm')['extended'])
        t=check(context)
        self.assertTrue(t['extended'])
        self.assertTrue(caution(NS(side=1,lane='RUNNER'),t))
        self.assertTrue(caution(NS(side=1,kind='STOP',lane='PENDING'),t))
        self.assertFalse(caution(NS(side=1,kind='LIMIT',lane='PENDING'),t))
        self.assertFalse(caution(NS(side=-1,lane='RUNNER'),t))
        self.assertFalse(check({'crowd':{'BTC':[NAME]}})['extended'])
        self.assertTrue(check({'crowd':{'BTC':[NAME,'Beecthor']}})['extended'])

    def test_receipt_scoped_to_symbol_and_content(self):
        snap={'updated':NOW,'research':{'daily_context':{'BTCUSDm':{'greed':90}}}}
        plan={'symbol':'BTCUSDm'}
        self.assertEqual(facts(plan,snap)['context.btc_daily_sentiment'],90)
        old=fingerprint(plan,snap)
        snap['research']['crowd']={'XAU':[NAME]}
        self.assertEqual(old,fingerprint(plan,snap))
        snap['research']['crowd']['BTC']=[NAME]
        self.assertNotEqual(old,fingerprint(plan,snap))
        self.assertNotIn(NAME,str(facts(plan,snap)))

class Orders(PendingCase,unittest.TestCase):
    def test_multiple_zones_transport(self):
        self.cfg['pending'].update(max_same_side_orders=2,max_own_map_orders=4,one_order_per_direction=False,multi_zone_structural_slots=True)
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        engine.warmup()
        a=self.plan(key='A')
        b=self.plan(kind='STOP',key='B')
        result=engine.execute_pending_map(a.symbol,[a,b],self.g.quote(a.symbol))
        self.assertEqual(result['sent'],2,result)
        engine.execute_pending_map(a.symbol,[a,b],self.g.quote(a.symbol))
        self.assertEqual(len(self.api.orders),2)

    def test_sample_only_updates_context(self):
        self.cfg['research']['youtube']=True
        self.cfg['extensions']['youtube']['enabled']=True
        w=ContextWorker(self.cfg,self.root,self.clock)
        self.addCleanup(w.close)
        engine=Engine(self.g,self.cfg,self.g.log,w)
        self.addCleanup(engine.close)
        w.sources['directos']={'updated':self.clock(),'data':{'rows':[live(now=self.clock())]}}
        cmd=dict(action='live_sample',name=NAME,url=URL,observed=self.clock(),body='Bitcoin euforia. BUY 1200')
        self.assertTrue(engine.handle_command(cmd)['ok'])
        self.assertEqual(w.read()['crowd'],{'BTC':[NAME]})
        self.assertFalse(engine.handle_command(dict(cmd,name='other'))['ok'])
        self.assertFalse(engine.handle_command(dict(cmd,observed=self.clock()-100))['ok'])
        self.assertFalse(self.api.sent)

class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_layout_reopen_and_permission_denial(self):
        from desktop_qt import StudioWindow
        from live_panel import open_panel,QMessageBox
        from portal_editor import apply,write,apply_button
        with tempfile.TemporaryDirectory() as folder:
            w=StudioWindow(folder,preview=True,start_actor=False)
            try:
                w.show()
                w.settings_panel.fields['pending.max_same_side_orders'][0].setCurrentIndex(2)
                cfg=desktop_release_config(load_config(w.settings_panel.draft()))
                self.assertEqual(cfg['mode'],'observe')
                self.assertEqual(cfg['pending']['max_own_map_orders'],6)
                self.assertTrue(cfg['pending']['multi_zone_structural_slots'])
                self.assertTrue(cfg['pending']['oco_cancel_opposite_on_fill'])
                self.assertEqual(cfg['risk'],w.cfg['risk'])
                original=list(w.metrics)
                state=dict(home=[['system','quick'],['activity','resource','coverage']],metrics=original[::-1])
                apply(w,state)
                write(w._layout_file,'arrangement',state)
                apply_button(w.mode_button,{'color':'#881234','radius':8})
                w.controller.cfg['extensions']['youtube']['enabled']=True
                w.controller.cfg['research']['youtube']=True
                w.controller.view={'research':{'directos':{'rows':[live(now=time.time())]}}}
                open_panel(w)
                w.live_panel.table.selectRow(0)
                with patch.object(QMessageBox,'exec',return_value=QMessageBox.StandardButton.No),patch.object(w.controller,'job') as job:
                    w.live_panel.ask()
                    job.assert_not_called()
                for shape,texture in [('Alien','Panales'),('Visor','Órbitas'),('Cerebro','Horizonte'),('Samoyedo','Retícula')]:
                    w.apply_visual(dict(w.cfg['studio'],avatar_shape=shape,panel_texture=texture))
                    self.assertFalse(w.grab().isNull())
            finally:
                w.close()
                self.app.processEvents()
            restored=StudioWindow(folder,preview=True,start_actor=False)
            try:
                self.assertEqual(list(restored.metrics),original[::-1])
                self.assertIs(restored.home_split.widget(0).layout().itemAt(0).widget(),restored._home_cards['system'][0])
            finally:
                restored.close()
                self.app.processEvents()

class Laboratory(unittest.TestCase):
    def test_hypotheses_are_per_type_and_direction(self):
        from strategy_adaptation import condition
        frames={'M15':{'rsi':56,'volume_ratio':1.3},'H1':{'trend':.5}}
        plan=dict(kind='STOP',side=1)
        self.assertTrue(condition('ORDERLY_BREAKOUT',plan,frames))
        self.assertIsNone(condition('PULLBACK',plan,frames))
        frames['M15']['volume_ratio']=2.8
        self.assertFalse(condition('ORDERLY_BREAKOUT',plan,frames))
        plan.update(kind='LIMIT',side=-1)
        frames['M15']['volume_ratio']=.95
        self.assertFalse(condition('PULLBACK',plan,frames))
        frames['H1']['trend']=-.55
        self.assertTrue(condition('PULLBACK',plan,frames))
        self.assertIsNone(condition('PULLBACK',plan,{}))
