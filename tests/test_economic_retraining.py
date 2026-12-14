"""Offline provider fixtures and MT5 simulations. Never access a trading account."""
from datetime import datetime
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from economic_calendar import agenda, collect, describe, html_releases, ical, release
from entry_safety import entry_policy
from engine import Engine
from evolution import DailyLearner, FEATURE_VERSION, EvolutionWorker
from execution import Blocked
from settings import DEFAULT,load_config
from tests.fixtures import PendingCase
from trade_network import KIND, intact, monitor, probability
from locale_time import LocaleTimeSettings


def utc(s):
    return datetime.fromisoformat(s+'+00:00').timestamp()


NOW=utc('2026-12-23T13:30')


def sample(source='BEA',when=NOW,age=0,error=''):
    item=release(source,'Personal Income and Outlays',when)
    return collect({'calendar:'+source:{'data':[item,item],'updated':NOW-age,'error':error}},NOW)


class Calendar(TestCase):
    def setUp(self):
        self.cfg=load_config(DEFAULT)

    def test_ics_revisions_dst_cancellation_and_folding(self):
        text="""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:one
SUMMARY:Consumer Price
 Index
DTSTART;TZID=US-Eastern:20260602T083000
END:VEVENT
BEGIN:VEVENT
UID:two
SUMMARY:Employment Situation
DTSTART;TZID=America/New_York:20261202T083000
END:VEVENT
BEGIN:VEVENT
UID:three
SUMMARY:GDP
DTSTART;VALUE=DATE-TIME:20261223T133000Z
END:VEVENT
BEGIN:VEVENT
UID:four
SUMMARY:Producer Price Index
DTSTART;TZID=America/New_York:20261203T083000
END:VEVENT
BEGIN:VEVENT
UID:four
SEQUENCE:2
STATUS:CANCELLED
END:VEVENT
BEGIN:VEVENT
SUMMARY:No timezone
DTSTART:20261201T083000
END:VEVENT
END:VCALENDAR"""
        out=list(ical('BLS',text.replace('Price\n Index','Price \n Index')))
        self.assertEqual([r['scheduled'] for r in out],[utc('2026-06-02T12:30'),utc('2026-12-02T13:30'),NOW])
        self.assertTrue(all(r['high'] for r in out))

    def test_official_pages_and_strategy_exception(self):
        cases=[
            ('BLS','Friday, January 9, 2026 08:30 AM Employment Situation for December 2025',['2026-01-09T13:30']),
            ('Census',"<td>Advance Report on Durable Goods--Manufacturers' Shipments, Inventories, and Orders</td><td>January 26, 2026</td><td>8:30 AM</td>",['2026-01-26T13:30']),
            ('BCE','04/02/2027 Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 2), followed by press conference',['2027-02-04T13:15','2027-02-04T13:45']),
            ('BoE','2027 confirmed dates Thursday 4 February February MPC Summary and minutes',['2027-02-04T12:00']),
            ('Fed','2027 FOMC Meetings October 26-27 Monetary Policy Strategy Meeting November 16-17*',['2027-11-17T19:00','2027-11-17T19:30'])]
        for src,raw,want in cases:
            with self.subTest(source=src):
                self.assertEqual([r['scheduled'] for r in html_releases(src,raw)],list(map(utc,want)))

    def test_world_calendar_and_separate_forecasts(self):
        from economic_calendar import international
        import json
        row={'country':'JPY','title':'BOJ Policy Rate','impact':'High','date':'2026-12-23T08:30:00-05:00',
             'forecast':'0.5%','previous':'0.25%'}
        data=list(international('Forex Factory',json.dumps([row,dict(row,date='2026-12-23T08:30:00')])))
        self.assertEqual(len(data),1)
        self.assertEqual(data[0]['scheduled'],NOW)
        self.assertEqual(data[0]['forecast'],'0.5%')
        cal=collect({'calendar:Forex Factory':{'updated':NOW,'data':data}},NOW)
        self.assertTrue(entry_policy(self.cfg,[],NOW,cal)['allowed'])
        self.cfg['capital_protection'].update(international_pause=True,macro_pause=False)
        self.assertFalse(entry_policy(self.cfg,[],NOW,cal)['allowed'])
        cal['events'][0]['currency']='USD'
        cal['events']+=sample()['events']
        self.assertTrue(entry_policy(self.cfg,[],NOW,cal)['allowed'])

    def test_expiration_duplicate_and_controls(self):
        cal=sample()
        self.assertEqual(len(cal['events']),1)
        self.assertEqual(entry_policy(self.cfg,[],NOW,cal)['code'],'EVENT_COOLDOWN')
        self.assertTrue(entry_policy(self.cfg,[],NOW+3600,cal)['allowed'])
        self.assertTrue(entry_policy(self.cfg,[],NOW,sample(age=7200))['allowed'])
        self.assertTrue(entry_policy(self.cfg,[],NOW+2,sample(age=7199))['allowed'])
        self.assertTrue(entry_policy(self.cfg,[],NOW,sample(error='timeout'))['allowed'])
        self.assertTrue(entry_policy(self.cfg,[],NOW,sample('BoE'))['allowed'])
        self.cfg['capital_protection'].update(europe_pause=True,macro_pause=False)
        self.assertFalse(entry_policy(self.cfg,[],NOW,sample('BCE'))['allowed'])
        self.assertTrue(entry_policy(self.cfg,[],NOW,cal)['allowed'])
        self.assertTrue(any(e.get('offline') for e in agenda({},utc('2026-12-09T18:00'))))
        self.assertIn('Personal Income',describe(cal,self.cfg['capital_protection'],NOW,LocaleTimeSettings.from_config(self.cfg)))

    def test_overlapping_releases(self):
        cal=sample()
        cal['events']+=sample('BLS',NOW+4500)['events']
        self.assertEqual(entry_policy(self.cfg,[],NOW,cal)['paused_until'],NOW+8100)

    def test_context_without_headline_bias(self):
        from research import ContextWorker
        with TemporaryDirectory() as root:
            worker=ContextWorker(self.cfg,root,clock=lambda:NOW)
            try:
                worker.sources={'calendar:BEA':{'data':[release('BEA','GDP',NOW)],'updated':NOW-1801}}
                view=worker.read()
                self.assertEqual(view['economic_calendar']['events'][0]['title'],'GDP')
                self.assertFalse(any(r.get('title')=='GDP' for r in view['news']))
            finally:
                worker.close()


class CalendarGate(PendingCase,TestCase):
    def test_actor_observes_forecast_without_order(self):
        from types import SimpleNamespace
        self.clock.now=NOW
        for symbol,tick in list(self.api.ticks.items()):
            self.api.set_quote(symbol,tick.bid,fill=False)
        self.cfg['capital_protection']['enabled']=True
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        engine.context=SimpleNamespace(read=lambda:{'economic_calendar':sample()},submit=lambda snapshot:None)
        view=engine.step()
        self.assertEqual(view['entry_safety']['code'],'EVENT_COOLDOWN')
        self.assertIn('BTCUSDm',view['event_reviews'][0]['symbols_reviewed'])
        self.assertFalse(self.api.sent)

    def test_final_gate_and_owned_only_withdrawal(self):
        self.clock.now=NOW
        for symbol,tick in list(self.api.ticks.items()):
            self.api.set_quote(symbol,tick.bid,fill=False)
        self.cfg['capital_protection'].update(enabled=True,strict_pending_quality=False,trade_pct=100,portfolio_pct=100,symbol_pct=100)
        self.g.refresh_history(force=True)
        self.g.economic_calendar=sample()
        with self.assertRaisesRegex(Blocked,'Personal Income'):
            self.g.prepare(self.plan())
        self.api.add_pending(self.plan())
        other=self.api.add_pending(self.plan('XAUUSDm'),magic=0)
        e=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(e.close)
        e.enforce_capital_protection(self.g.snapshot())
        self.assertEqual(self.api.orders,[other])


def rows(n,flip_after=10000):
    from akira_version import BUILD_ID
    from strategy_choice import STRATEGY_VERSION,SELECTOR_VERSION,selected
    return [dict(campaign_id=str(i),confirmed=True,campaign_complete=True,
                 strategy_id='H1',strategy_version=STRATEGY_VERSION,selector_version=SELECTOR_VERSION,
                 execution_build=BUILD_ID,selector_id=selected(DEFAULT),lane='PENDING',
                 feature_version=FEATURE_VERSION,symbol='BTCUSDm',
                 features=[(-1)**i,(-1)**(i//2)]+[0]*8,
                 net=(-1)**(i+i//2)*(1 if i<flip_after else -1),
                 opened_at=1700000000+i*7200,closed_at=1700000040+i*7200) for i in range(n)]


class Retraining(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=tmp.name

    def test_network_learns_nonlinear_interactions_and_survives_restart(self):
        model=DailyLearner(self.root)
        self.assertFalse(model.run(rows(79),NOW)['champions'])
        state=model.run(rows(100),NOW+65)
        active=state['champions']['BTCUSDm']
        self.assertTrue(intact(active))
        self.assertEqual(active['weights']['kind'],KIND)
        self.assertLess(active['train_end'],active['test_start'])
        self.assertGreater(probability(active['weights'],[1,1]+[0]*8),.55)
        again=DailyLearner(self.root)
        with patch('evolution.fit_network',side_effect=AssertionError('duplicate')):
            self.assertEqual(again.run(rows(110),NOW+180)['champions']['BTCUSDm'],active)
        self.assertTrue(again.run(rows(120),NOW+300)['reports']['BTCUSDm']['evaluation_end']>active['evaluation_end'])

    def test_drift_deactivates_or_restores_valid_backup(self):
        model=DailyLearner(self.root)
        active=model.run(rows(100),NOW)['champions']['BTCUSDm']
        state=model.run(rows(120,100),NOW+120)
        self.assertFalse(state['champions'])
        self.assertIn('Deterioro',state['history'][-1]['event'])
        from evolution import evaluate
        old=dict(active,weights=[0,-5]+[0]*9)
        old.pop('model_id')
        recent=rows(120)[100:]
        for r in recent:r['net']=-r['features'][0]
        restored,msg=monitor(active,old,recent,evaluate)
        self.assertIn('restauró',msg)
        self.assertEqual(restored,old)

    def test_atomic_write_and_no_leak_between_accounts(self):
        cfg=load_config(DEFAULT)
        cfg['knowledge']['enabled']=False
        worker=EvolutionWorker(cfg,self.root)
        self.addCleanup(worker.close)
        for account,count in ((1,100),(2,12),(1,100)):
            worker.submit({'confirmed_learning_outcomes':rows(count),'learning_account':[account,'Demo']})
            worker.cycle()
            self.assertEqual(bool(worker.read()['daily_learning']['family_champions']),account==1)
        cfg['learning']['daily_outcome_learning']=False
        worker.update(cfg)
        worker.cycle()
        self.assertFalse(worker.read()['daily_learning'])
        learner=DailyLearner(self.root)
        state=learner.run(rows(100),NOW)
        with patch('pathlib.Path.replace',side_effect=OSError('disk full')),self.assertRaises(OSError):
            learner.run(rows(125),NOW+240)
        self.assertEqual(learner.state,state)
        self.assertEqual(DailyLearner(self.root).state,state)


class CalendarDesktop(TestCase):
    def test_calendar_text_and_app_hooks_on_reopen(self):
        from PySide6.QtWidgets import QApplication
        from desktop_qt import StudioWindow
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as root:
            for _ in range(2):
                window=StudioWindow(root,preview=True,start_actor=False)
                try:
                    window.controller.view={'as_of_utc':NOW,'research':{'economic_calendar':sample()}}
                    with patch.object(window,'dialog_text') as dialog:
                        window.show_calendar()
                        self.assertIn('Personal Income and Outlays',dialog.call_args.args[1])
                    panel=window.settings_panel
                    self.assertTrue(panel.fields['capital_protection.macro_pause'][1]())
                    self.assertFalse(panel.fields['capital_protection.international_pause'][1]())
                    self.assertTrue(panel.fields['learning.daily_outcome_learning'][1]())
                finally:
                    window.close()
                    self.assertTrue(window._app_hooks_removed)
                    app.processEvents()
