"""Offline regression scenarios. No broker, public feeds or actual orders."""
import time
from concurrent.futures import Future
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace as Frame
from unittest import TestCase
from unittest.mock import patch,Mock
from tests import test_research_monitor as monitor, test_studio_rev10_sources_speed as speed
from tests.test_classic_impulse import history
from tests.fixtures import PendingCase
from execution_review import request_id,fingerprint
from strategy import Bar
from movement import structural_retest
from decision_trace import describe,record,report_copy

NOW=monitor.NOW

def scenario(side):
    bars=history()
    def candle(t,o,h,l,c):
        level=lambda n:50000+side*n
        return Bar(t,level(o),max(level(h),level(l)),min(level(h),level(l)),level(c),30)
    bars[-1]=candle(3900,90,450,80,400)
    def wide(tf):
        return Frame(bars=[candle(tf,0,100,-100,10)],trend=.4*side,
                     highs=[(50800,0)],lows=[(49200,0)])
    return dict(M1=Frame(atr=60,bars=[candle(4140,380,450,380,400)]),
                M5=Frame(atr=240,volume_ratio=1.7,bars=bars,highs=[],lows=[]),
                M15=wide(2700),H1=wide(0))

class Breakouts(TestCase):
    def test_retest_both_directions(self):
        for side in (1,-1):
            f=scenario(side)
            p,=structural_retest(f)
            self.assertEqual((p.kind,p.side,p.level,p.timeframe),('LIMIT',side,50000+side*100,'M5'))
            self.assertGreater(side*(p.level-p.stop),0)
            self.assertGreater(side*(p.target-p.level),abs(p.level-p.stop)*1.8)
    def test_no_return_or_overrun_or_gap(self):
        for extra in [Bar(4200,50400,50420,50100,50300),Bar(4200,50400,50800,50300,50400),
                      Bar(4260,50400,50450,50300,50400)]:
            f=scenario(1)
            f['M1'].bars.append(extra)
            self.assertFalse(structural_retest(f))
    def test_require_alignment_volume_closed_bars_and_real_target(self):
        for tf,key,value in [('H1','trend',0),('M15','bars',[]),('M5','volume_ratio',.4),
                             ('M5','volume_ratio',4),('H1','bars',[Bar(3600,1,1,1,1)])]:
            f=scenario(-1)
            setattr(f[tf],key,value)
            self.assertFalse(structural_retest(f))
        f=scenario(1)
        f['H1'].highs=f['M15'].highs=[]
        self.assertFalse(structural_retest(f))
    def test_history_bounded_and_private(self):
        h={}
        for i in range(130):
            record(h,'BTCUSDm',4200+i*60,dict(state='ESPERA',detail='saldo 937'),{}, {},[])
        self.assertEqual(len(h['BTCUSDm']),120)
        self.assertNotIn('937',describe(dict(decision_log=h),True))
        self.assertIn('937',describe(dict(decision_log=h)))
        view=dict(symbols=dict(BTCUSDm=dict(bars_by_timeframe=dict(M1=[dict(close=1)]))))
        report_copy(view)['symbols']['BTCUSDm']['bars_by_timeframe']['M1'][0]['close']=42
        self.assertEqual(view['symbols']['BTCUSDm']['bars_by_timeframe']['M1'][0]['close'],1)

class Queue(TestCase):
    setUp=monitor.Priority.setUp
    def test_renewed_old_id_survives_history_rotation(self):
        w=self.w
        w.request_pending_reviews([self.plan],self.snap)
        for i in range(72):
            w.pending_reviews['past'+str(i)]=dict(state='COMPLETE',updated=NOW)
        w.request_pending_reviews([dict(self.plan,tp=23)],self.snap)
        self.assertLessEqual(len(w.pending_reviews),64)
        w._pending_tick(NOW,{})
        self.assertEqual(w.pending_reviews[self.pid]['state'],'RUNNING')
        self.assertEqual(w.pending_batch[0]['plan']['tp'],23)
    def test_orphan_cannot_block_new_work(self):
        self.w.pending_queue['obsolete']=dict(plan=self.plan)
        self.w.request_pending_reviews([self.plan],self.snap)
        self.w._pending_tick(NOW,{})
        self.assertTrue(self.w.ai_pool.submit.called)
        self.assertNotIn('obsolete',self.w.pending_queue)
    def test_rejoin_only_same_inflight_attempt(self):
        w=self.w
        w.request_pending_reviews([self.plan],self.snap)
        w._pending_tick(NOW,{})
        original=w.pending_reviews[self.pid]['attempt_id']
        w.request_pending_reviews([dict(self.plan,tp=23)],self.snap)
        self.assertNotEqual(w.pending_reviews[self.pid]['attempt_id'],original)
        w.request_pending_reviews([self.plan],self.snap)
        self.assertEqual(w.pending_reviews[self.pid]['attempt_id'],original)
        self.future.set_result({self.pid:dict(data=dict(verdict='REJECT'))})
        w._pending_tick(NOW,{})
        self.assertEqual(w.pending_reviews[self.pid]['data']['verdict'],'REJECT')
        w.ai_pool.submit.assert_called_once()
    def test_fairness_and_no_stale_verdict(self):
        w=self.w
        other=dict(self.plan,key='second')
        pid=request_id(other)
        self.snap['required_pending_reviews'].append(pid)
        w.request_pending_reviews([self.plan],self.snap)
        w._pending_tick(NOW,{})
        w.request_pending_reviews([dict(self.plan,tp=28),other],self.snap)
        self.future.set_result({self.pid:dict(data=dict(verdict='APPROVE'))})
        w.ai_pool.submit.return_value=Future()
        w._pending_tick(NOW,{})
        self.assertEqual(w.pending_reviews[pid]['state'],'RUNNING')
        self.assertNotIn('data',w.pending_reviews[self.pid])
    def test_new_m5_invalidates_order(self):
        p=dict(self.plan,signal_timeframe='M5')
        previous=fingerprint(p,self.snap)
        self.snap['symbols']['BTCUSDm']['frames']['M5']=dict(last_bar=NOW-300)
        self.assertNotEqual(previous,fingerprint(p,self.snap))

class Summary(TestCase):
    setUp=speed.SmallReviewTests.setUp
    view=speed.SmallReviewTests.view
    def test_truncated_summary_only_retries_once(self):
        error=RuntimeError('La respuesta estructurada del motor local quedó incompleta')
        complete='{"XAUUSDm":{"bias":0,"confidence":0,"note":"Esperar"}}'
        with patch('research.ollama_status',return_value={'models':['Qwen3-4B-Q4_K_M.gguf']}),patch('research.ollama_chat',side_effect=[error,complete]) as chat:
            result=self.worker._summary_impl(self.view(),{})
            self.assertEqual(chat.call_count,2)
            self.assertTrue(result['_meta']['retried_short_summary'])

class EngineTrace(PendingCase,TestCase):
    live_review_guard=True
    def test_observe_only(self):
        from engine import Engine
        self.cfg['mode']='observe'
        e=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(e.close)
        view=e.step()
        self.assertIn('BTCUSDm',view['decision_log'])
        self.assertFalse(self.api.orders_get())

class Screen(TestCase):
    def test_automatic_player_yields_and_pauses(self):
        from PySide6.QtWidgets import QApplication
        from desktop_qt import StudioWindow
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as root:
            w=StudioWindow(root,preview=True,start_actor=False)
            try:
                w.show()
                app.processEvents()
                screen=w.monitor
                row=dict(monitor.item(),checked=time.time())
                key=(row['url'],row['checked'])
                with patch('research_screen.enabled',return_value=True):
                    for i in range(2):
                        screen.session=(Event(),row,key)
                        screen.accept(dict(key=key,error='synthetic'))
                    self.assertGreater(screen.retry_after,time.time()+850)
                    player=screen.player=Mock()
                    screen.hide()
                    app.processEvents()
                    player.cancel_capture.assert_called_once()
                    screen.toggle()
                    screen.toggle()
                    self.assertEqual(screen.retry_after,0)
            finally:w.close()

class PlannerRoute(PendingCase,TestCase):
    live_review_guard=True
    def test_both_directions_enter_the_planner_under_desktop_limits(self):
        from dataclasses import replace
        from settings import desktop_release_config,load_config,DEFAULT
        from strategy import build_setups,symbol_strategy
        from engine import Engine
        symbol='BTCUSDm'
        self.cfg=desktop_release_config(load_config(DEFAULT))
        self.cfg['mode']='observe'
        self.g.cfg=self.cfg
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        engine.step()
        planner=engine.planner
        cache=planner.caches[symbol]
        for side in (1,-1):
            data=scenario(side)
            stamp=int(self.clock()//3600*3600)-3600
            self.clock.now=stamp+4200
            for tf,f in cache.frames.items():
                if tf in data:
                    d=data[tf]
                    bars=tuple(replace(b,time=b.time+stamp) for b in d.bars)
                    cache.frames[tf]=replace(f,bars=bars,atr=getattr(d,'atr',220),trend=side*.75,
                        volume_ratio=1.7,highs=((50600,stamp),),lows=((49400,stamp),))
                else:cache.frames[tf]=replace(f,highs=(),lows=(),trend=.65*side)
            self.api.set_quote(symbol,50000+side*400,fill=False)
            q=self.g.quote(symbol)
            setups,_=build_setups(cache.frames,symbol_strategy(self.cfg,symbol))
            imp=[p for p in setups if p.key.startswith('IMPULSE:M5:')]
            plans=planner.proposed_pending_plans(symbol,imp,q,all_candidates=True,presence=True,financial_gate=True)
            self.assertEqual([(p.side,p.signal_timeframe) for p in plans],[(side,'M5')])
            self.assertFalse(self.api.orders_get())

class PublicPreview(TestCase):
    def test_only_complete_small_frames(self):
        from live_markets import preview_frames
        frame=b'\xff\xd8JPEG\xff\xd9'
        with patch('live_markets.subprocess.run',return_value=Mock(stdout=frame*10)):
            self.assertEqual(preview_frames('ffmpeg','test'),(frame,)*6)
        with patch('live_markets.subprocess.run',side_effect=OSError()):
            self.assertEqual(preview_frames('ffmpeg','test'),())
