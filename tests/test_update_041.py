"""Field regressions from the November 30 specification; no broker or public HTTP."""
import copy
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as Namespace
from urllib.error import HTTPError
from unittest.mock import Mock,patch

from chat_store import ChatStore
from execution import Blocked
from knowledge import KnowledgeStore
from knowledge_update import KnowledgeUpdater
from reference_library import CATALOG, REFERENCE_PAGES, update_reference
from runner_policy import RunnerExitPolicy, m30_expiry, m30_pending
from settings import DEFAULT, load_config, save_config
from strategy import Bar
from strategy_choice import allows, tag
from tests.fixtures import PendingCase


class LibraryUpdate(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)

    def test_eight_sources_are_preserved_and_the_other_four_recover(self):
        now=[time.time()]
        recovered=False
        attempted=[]
        def fetch(root,url):
            attempted.append(url)
            if url in {row[1] for row in CATALOG[8:]} and not recovered:
                raise TimeoutError('temporary')
            KnowledgeStore(root).put({'url':url,'title':'Material indexado','body':'La heliosfera se extiende más allá de los planetas.',
                                      'fetched':now[0],'status':'indexed'})
            return {'fetched':now[0],'characters':60}
        updater=KnowledgeUpdater({'knowledge':{'automatic_cache':False}},self.root,clock=lambda:now[0],fetch=fetch)
        self.addCleanup(updater.close)
        updater.tick()
        self.assertEqual((updater.read()['current'],updater.read()['total']),(8,12))
        self.assertEqual(updater.read()['processed'],12)
        self.assertEqual(updater.read()['state'],'ACTUALIZACIÓN PARCIAL')
        recovered=True
        attempted.clear()
        now[0]=updater.next_due
        updater.tick()
        self.assertEqual((updater.read()['current'],updater.read()['total']),(12,12))
        self.assertCountEqual(attempted,[row[1] for row in CATALOG[8:]])
        self.assertTrue(KnowledgeStore(self.root).passages('heliosfera'))

    def test_provider_fallback_is_indexed_with_the_url_actually_read(self):
        primary,mirror=REFERENCE_PAGES[7]
        error=HTTPError(primary,403,'Forbidden',{},None)
        with patch('reference_library.read_web',side_effect=[error,{'url':mirror,'title':'Jazz',
                'body':'Orígenes del jazz y tradición musical de Nueva Orleans. '*10,'fetched':1.0}]) as reader:
            result=update_reference(self.root,CATALOG[7][1])
        self.assertTrue(result['fallback'])
        self.assertEqual([call.args[0] for call in reader.call_args_list],[primary,mirror])
        self.assertEqual(KnowledgeStore(self.root).passages('jazz')[0]['url'],mirror)

    def test_literature_and_history_have_independent_alternatives_through_access_errors(self):
        for index,term in ((5,'Quijote'),(8,'Independence')):
            first,second,third=REFERENCE_PAGES[index]
            blocked=[HTTPError(url,403,'Forbidden',{},None) for url in (first,second)]
            page={'url':third,'title':term,'body':(term+' · Texto de referencia atribuido. ')*35,'fetched':time.time()}
            with self.subTest(term=term),patch('reference_library.read_web',side_effect=[*blocked,page]) as read:
                row=update_reference(self.root,CATALOG[index][1])
                self.assertEqual([c.args[0] for c in read.call_args_list],[first,second,third])
                self.assertEqual(row['resolved_url'],third)
                self.assertTrue(row['fallback'])
                self.assertEqual(KnowledgeStore(self.root).passages(term)[0]['url'],third)

    def test_recent_legacy_landing_page_is_revisited_without_losing_its_text(self):
        now=time.time()
        ref=CATALOG[0]
        store=KnowledgeStore(self.root)
        store.put({'url':ref[1],'kind':'reference_web','status':'read','body':'Texto previo','fetched':now})
        fetch=Mock(side_effect=TimeoutError('temporary'))
        updater=KnowledgeUpdater({'knowledge':{'automatic_cache':False}},self.root,clock=lambda:now,fetch=fetch)
        self.addCleanup(updater.close)
        with patch('knowledge_update.CATALOG',[ref]):updater.tick()
        fetch.assert_called_once_with(self.root,ref[1])
        self.assertEqual(store.get(ref[1])['body'],'Texto previo')
        self.assertTrue(updater.read()['sources'][0]['cached_content'])


class IndependentRisk(PendingCase,unittest.TestCase):
    def test_symbol_state_switches_in_place_and_keeps_protection_running(self):
        from engine import Engine
        self.cfg['mode']='observe'
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        btc=engine.planner.caches['BTCUSDm']
        gold=engine.planner.caches['XAUUSDm']
        self.assertIsNot(btc.analysis_executor,gold.analysis_executor)
        for index,(enabled,disabled) in enumerate((({'BTCUSDm'},{'XAUUSDm'}),(set(),{'BTCUSDm','XAUUSDm'}),
                 ({'XAUUSDm'},{'BTCUSDm'}),({'BTCUSDm','XAUUSDm'},set())),1):
            config=copy.deepcopy(self.cfg)
            config['symbols']={symbol:symbol in enabled for symbol in self.cfg['symbols']}
            ack=engine.handle_command({'action':'apply_settings','config':config,'settings_revision':index})
            self.assertTrue(ack['settings_applied'])
            self.assertEqual(set(engine.planner.caches),enabled)
            if index==1:self.assertIs(engine.planner.caches['BTCUSDm'],btc)
            with patch.object(engine.positions,'step') as protect:
                view=engine.step()
            protect.assert_called_once()
            self.assertTrue(all(view['status'][symbol]['state']=='DESACTIVADO' for symbol in disabled))
            self.assertTrue(disabled.isdisjoint(view['candidates']))
        self.assertFalse(self.api.sent)

    def test_save_keeps_btc_and_gold_profiles_independent(self):
        config=load_config(DEFAULT)
        config['instrument_risk']['BTCUSDm'].update(risk_mode='percent',risk_value=1.5)
        config['instrument_risk']['XAUUSDm'].update(risk_mode='money',risk_value=25.0)
        config['symbols']['XAUUSDm']=False
        save_config(config,self.root/'config.json')
        reloaded=load_config(self.root/'config.json')
        self.assertEqual(reloaded['instrument_risk'],config['instrument_risk'])
        self.assertEqual(reloaded['risk'],config['risk'])

    def test_minimum_lot_examples_reject_without_widening_budget_or_moving_stop(self):
        self.cfg['risk'].update(max_trade_money=60,max_trade_pct=100,slippage_spread_fraction=0)
        self.cfg['capital_protection']['enabled']=False
        self.cfg['instrument_risk']['XAUUSDm'].update(risk_mode='money',risk_value=25.0)
        snap=self.g.snapshot()
        self.assertEqual(self.g.trade_cap(snap,'BTCUSDm'),60)
        for amount in (38.0,51.05):
            with self.subTest(amount=amount):
                plan=self.plan('XAUUSDm')
                plan=replace(plan,sl=plan.entry-amount+.02,tp=plan.entry+150)
                before=copy.deepcopy(self.cfg)
                diagnostic=self.g.funding_diagnostic(plan,snap)
                self.assertAlmostEqual(diagnostic['minimum_risk_usd'],amount,places=2)
                self.assertEqual(diagnostic['available_usd'],25.)
                self.assertFalse(diagnostic['minimum_fits'])
                self.assert_blocked(plan)
                self.assertEqual(self.cfg,before)
                self.assertEqual(diagnostic['proposal_id'],plan.key)

    def test_prepared_order_is_rechecked_after_its_symbol_profile_changes(self):
        plan=self.plan()
        prepared=self.g.prepare(plan)
        self.cfg['instrument_risk']['BTCUSDm'].update(risk_mode='money',risk_value=.20)
        with self.assertRaises(Blocked):self.g.send(prepared)
        self.assertFalse(self.api.sent)

    def test_m30_expires_at_signal_boundary_and_requires_broker_support(self):
        plan=replace(self.plan(kind='STOP'),key='RUN:M30:1:test',bar_time=int(self.clock())-1800)
        self.assertEqual(self.g.pending_plan_time(Namespace(expiration_mode=4),plan)['expiration'],m30_expiry(plan))
        with self.assertRaises(Blocked):self.g.pending_plan_time(Namespace(expiration_mode=1),plan)
        self.clock.advance(3600)
        with self.assertRaises(Blocked):self.g.pending_plan_time(Namespace(expiration_mode=4),plan)


class M30Strategy(unittest.TestCase):
    def test_confirmed_retest_produces_attributed_stop_and_only_when_selected(self):
        now=54000
        early=[Bar(32400+i*1800,98,100,97,99,100) for i in range(9)]
        bars=early+[Bar(48600,99,102,98,101,100),Bar(50400,101,102,100.2,100.7,100),
                    Bar(52200,100.8,103,100.6,102.6,100)]
        mid=Namespace(bars=bars,atr=2.)
        hour=Namespace(bars=[Namespace(time=i) for i in (43200,46800,50400)],
                       trend=.8,highs=[(112,46000)],lows=[])
        quote=Namespace(ask=102.85,bid=102.75,spread=.10)
        plan=m30_pending('BTCUSDm',{'M30':mid,'H1':hour},quote,now)
        self.assertIsNotNone(plan)
        self.assertEqual((plan.signal_timeframe,plan.kind,plan.lane),('M30','STOP','PENDING'))
        config=load_config(DEFAULT)
        self.assertFalse(allows(plan,config))
        config['instrument_risk']['BTCUSDm']['strategy']='RUNNER_M30'
        self.assertTrue(allows(plan,config))
        self.assertFalse(allows(replace(plan,symbol='XAUUSDm'),config))
        tagged=tag(plan,config)
        self.assertEqual(tagged.strategy_id,'RUNNER_M30')
        self.assertEqual(RunnerExitPolicy.timeframe(tagged.to_dict(),config),'M30')
        self.assertIsNone(m30_pending('BTCUSDm',{'M30':mid,'H1':hour},quote,now-1))


class CallAndChat(unittest.TestCase):
    def test_generic_order_request_asks_for_symbol_or_requests_read_only_analysis(self):
        from studio_controller import StudioController
        bridge=Mock()
        bridge.request.return_value={'ok':False,'error':'No hay candidata financiable'}
        controller=Namespace(bridge=bridge)
        question=StudioController.call_operation(controller,'Mete una orden',{})
        self.assertIn('Bitcoin o de oro',question)
        bridge.request.assert_not_called()
        reply=StudioController.call_operation(controller,'Mete una orden de oro',{})
        bridge.request.assert_called_once_with({'action':'assistant_analyze_pending','symbol':'XAUUSDm'})
        self.assertIn('No hay candidata financiable',reply)

    def test_local_call_history_expires_and_deletes_separately_from_chat(self):
        with tempfile.TemporaryDirectory() as folder:
            store=ChatStore(folder)
            self.assertFalse(load_config(DEFAULT)['studio']['save_call_transcripts'])
            store.append('user','Mi chat escrito')
            with patch('chat_store.time.time',return_value=10.):
                store.record_call_turn('old','Turno viejo','Respuesta vieja')
            with patch('chat_store.time.time',return_value=store.CALL_RETENTION_SECONDS+20.):
                store.record_call_turn('new','Turno reciente','Respuesta reciente')
                self.assertEqual([r['session'] for r in store.call_history()],['new'])
                self.assertEqual(store.clear_call_history(),1)
                self.assertEqual(store.call_history(),[])
            self.assertEqual(store.history()[0]['text'],'Mi chat escrito')
