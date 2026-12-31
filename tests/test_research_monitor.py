"""Isolated desktop, dispatch and evidence tests. No external service or trade."""
from concurrent.futures import Future
from threading import Event
from unittest import TestCase
from unittest.mock import Mock,patch
from tempfile import TemporaryDirectory
import time
from tests.test_akira_110 import NOW,item
from settings import DEFAULT,load_config,desktop_release_config
from research import ContextWorker
from execution_review import facts,fingerprint,request_id
from public_media import observations

class Priority(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.w=ContextWorker(desktop_release_config(load_config(DEFAULT)),temp.name,lambda:NOW)
        self.addCleanup(self.w.close)
        self.plan=dict(symbol='BTCUSDm',review_scope='EXECUTION',entry=20,sl=19,tp=22,side=1,key='abc')
        self.pid=request_id(self.plan)
        self.snap=dict(updated=NOW,symbols={'BTCUSDm':dict(quote_time=NOW,frames=dict(H1=dict(rsi=61)))},
                       research=dict(broadcasts=[observations(item(n),'Bitcoin retest',NOW) for n in (0,1)]),
                       required_pending_reviews=[self.pid])
        self.w.snapshot=dict(as_of_utc=NOW-7,symbols={'BTCUSDm':dict(quote_time=NOW-7,frames=dict(H1=dict(rsi=32)))})
        self.future=Future()
        self.w.ai_pool=Mock()
        self.w.ai_pool.submit.return_value=self.future

    def test_current_evidence_and_immediate_wakeup(self):
        w=self.w
        self.assertEqual(w.request_pending_reviews([self.plan],self.snap),[self.pid])
        w.wake.clear()
        w._pending_tick(NOW,{'web':'archive'})
        row=w.pending_batch[0]
        self.assertEqual(row['fingerprint'],fingerprint(self.plan,self.snap))
        self.assertEqual(facts(self.plan,row['snapshot'])['context.mentions_ORDERLY_BREAKOUT'],2)
        self.assertEqual(w.ai_pool.submit.call_args.args[2],{})
        self.future.set_result({self.pid:dict(data=dict(verdict='REJECT'))})
        self.assertTrue(w.wake.is_set())
        w._pending_tick(NOW,{})
        self.assertTrue(w.review_ready.is_set())
        self.assertEqual(w.pending_reviews[self.pid]['data']['verdict'],'REJECT')

    def test_newer_close_prevents_outdated_dispatch(self):
        self.w.snapshot.update(as_of_utc=NOW+1,markets={'BTCUSDm':dict(scheduled_closed=True)})
        self.w.request_pending_reviews([self.plan],self.snap)
        self.w._pending_tick(NOW+1,{})
        self.assertFalse(self.w.ai_pool.submit.called)
        self.assertEqual(self.w.pending_reviews[self.pid]['state'],'ERROR')

    def test_only_background_reviews_yield(self):
        w=self.w
        w._pending_cancel=Event()
        w.pending_batch=[dict(plan=dict(review_scope='EXECUTION'))]
        w.request_pending_reviews([self.plan],self.snap)
        self.assertFalse(w._pending_cancel.is_set())
        w.pending_batch=[dict(plan={})]
        w.request_pending_reviews([dict(self.plan,tp=23)],self.snap)
        self.assertTrue(w._pending_cancel.is_set())

class Monitor(TestCase):
    def test_restricted_sources_do_not_launch(self):
        from research_screen import candidate,activity,web_story
        row=item()
        entry=dict(row,code='FORMAT',observed=NOW)
        self.assertTrue(candidate(row,entry,NOW))
        for key in ['AUTH_REQUIRED','ACCESS_DENIED','RATE_LIMITED','CERTIFICATE_ERROR','SAMPLE']:
            self.assertFalse(candidate(row,dict(entry,code=key),NOW))
        self.assertFalse(candidate(row,entry,NOW+301))
        self.assertFalse(candidate(dict(row,url='https://invalid.test/'),entry,NOW))
        data=dict(sources={'calendar:BLS':dict(last_attempt=NOW,inflight=True),
              'news':dict(error='API_KEY',last_attempt=NOW-1)},news=[dict(title='T',url='https://abc.test/?key=X')])
        self.assertTrue(activity(data,NOW)[0][0])
        self.assertNotIn('API_KEY',str(activity(data,NOW)))
        self.assertEqual(web_story(data,0),('abc.test','T'))

    def test_only_matching_live_sample_enters_pipeline(self):
        from PySide6.QtWidgets import QApplication
        from desktop_qt import StudioWindow
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as root:
            w=StudioWindow(root,preview=True,start_actor=False)
            try:
                w.show()
                app.processEvents()
                now=time.time()
                source=dict(item(),checked=now)
                key=(source['url'],now)
                screen=w.monitor
                with patch('live_panel.enabled',return_value=True),patch('research_screen.enabled',return_value=True),patch.object(w.controller,'request',return_value=True) as request:
                    screen.session=(Event(),source,key)
                    screen.accept(dict(key=('other',now),body='ignore',observed=now))
                    request.assert_not_called()
                    screen.accept(dict(key=key,body='XAU retest',observed=now))
                    self.assertEqual(request.call_args.args[0]['action'],'live_sample')
                    screen.session=(Event(),source,key)
                    screen.toggle()
                    screen.accept(dict(key=key,body='BTC retest',observed=now))
                    request.assert_called_once()
            finally:
                w.close()
                app.processEvents()
