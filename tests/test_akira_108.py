import json
import math
import tempfile
import threading
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock
from strategy import Bar
from market_context import context, sentiment, schedule
from market_scenarios import scenario, defer_reason
from media_review import Request, video_url
from scenario_learning import update
from settings import DEFAULT, load_config
from tests.fixtures import PendingCase

NOW=1800000000
URL='https://www.youtube.com/watch?v=AbCdEfg1234'


def chart(values=None):
    values=values or [47000+(-1)**i*100 for i in range(26)]
    return [Bar(NOW-900*(26-i),x,x+40,x-40,x) for i,x in enumerate(values)]


def observe(bars,now=NOW):
    return scenario('BTCUSDm',{'M15':NS(bars=bars)},now)


class Price(unittest.TestCase):
    def test_range(self):
        view=observe(chart())
        self.assertEqual(view['state'],'RANGE')
        self.assertEqual(view['round_above'],50000)
        self.assertTrue(defer_reason(NS(entry=47000,side=-1),view,{}))
        self.assertFalse(defer_reason(NS(entry=47130,side=-1),view,{}))

    def test_compression(self):
        bars=chart()
        for i in range(16,26):
            bars[i]=Bar(bars[i].time,47000,47010,46990,47000)
        self.assertEqual(observe(bars)['state'],'SQUEEZE')

    def test_invalid_or_current_bars(self):
        for delta in (-1,900):
            self.assertEqual(observe(chart(),NOW+delta)['state'],'UNKNOWN')
        bars=chart()
        bars[2]=bars[3]
        self.assertEqual(observe(bars)['state'],'UNKNOWN')
        bars=chart()
        bars[0]=Bar(bars[0].time,47000,math.nan,46800,47000)
        self.assertEqual(observe(bars)['state'],'UNKNOWN')

    def test_breakout_is_not_a_short_at_a_round_price(self):
        bars=chart()
        bars[-2]=Bar(NOW-1800,47100,49800,47050,49750)
        self.assertEqual(observe(bars)['state'],'TEST')
        bars[-1]=Bar(NOW-900,49750,50030,49740,50000)
        setup=observe(bars)
        self.assertEqual(setup['state'],'BREAKOUT')
        self.assertTrue(defer_reason(NS(entry=50000,side=-1),setup,{}))
        buy=NS(side=1,lane='RUNNER',entry=50000)
        self.assertFalse(defer_reason(buy,setup,{}))
        self.assertTrue(defer_reason(buy,setup,dict(greed=90,detail='BTC')))
        self.assertTrue(defer_reason(buy,setup,dict(pressure=-1,detail='QQQ')))

    def test_rejection_needs_two_closes(self):
        bars=chart()
        bars[-2]=Bar(NOW-1800,47000,47280,46970,47020)
        bars[-1]=Bar(NOW-900,47020,47050,46980,47000)
        self.assertNotEqual(observe(bars)['state'],'REJECTION')
        bars[-1]=Bar(NOW-900,47020,47050,46890,46910)
        self.assertEqual(observe(bars)['direction'],-1)
        self.assertEqual(observe(bars)['state'],'REJECTION')

    def test_uptrend(self):
        self.assertEqual(observe(chart([44000+i*100 for i in range(24)]+[46300,46300]))['state'],'TREND')


class Admission(PendingCase,unittest.TestCase):
    def test_guard_only_defers_never_authorizes(self):
        from engine import Engine
        from execution import Blocked
        from dataclasses import replace
        engine=Engine(self.g,self.cfg,self.g.log)
        self.addCleanup(engine.close)
        self.cfg['execution']['require_primary_structural_engine']=True
        plan=replace(self.plan(),entry=47000)
        with patch.object(engine,'scenario_report',return_value=dict(observe(chart()),external={},summary='Rango')),patch(
                'trade_quality_gate.evaluate',return_value=dict(allowed=True,checks=[])),patch(
                'movement.impulse_conflict',return_value=''),patch.object(engine,'entry_safety',return_value=dict(allowed=True)):
            with self.assertRaisesRegex(Blocked,'centro'):
                engine.entry_quality_guard(plan,None)
        self.assertFalse(self.api.sent)


class External(unittest.TestCase):
    def test_instrument_and_time(self):
        with self.assertRaises(ValueError):
            sentiment(lambda url:{'data':[dict(timestamp=NOW+60,value=95)]},NOW)
        row=sentiment(lambda url:{'data':[dict(timestamp=NOW,value=85)]},NOW)
        data={'daily:sentiment':dict(updated=NOW,data=row)}
        self.assertEqual(context('BTCUSDm',data,NOW)['greed'],85)
        self.assertNotIn('greed',context('XAUUSDm',data,NOW))
        self.assertNotIn('greed',context('BTCUSDm',data,NOW+7200))
        data['daily:sentiment']['error']='failed'
        self.assertNotIn('greed',context('BTCUSDm',data,NOW))

    def test_jobs_respect_settings(self):
        cfg=load_config(DEFAULT)
        cfg['symbols']={'XAUUSDm':True}
        jobs=schedule(cfg,lambda:NOW,None)
        self.assertIn('daily:GC=F',jobs)
        self.assertNotIn('daily:sentiment',jobs)
        cfg['research']['global_markets']=False
        self.assertFalse(schedule(cfg,lambda:NOW,None))

    def test_pressure_requires_benchmark_and_equity(self):
        today=datetime.fromtimestamp(NOW,timezone.utc).date()
        def row(change):
            points={(today-timedelta(days=26-i)).isoformat():100+i%3 for i in range(25)}
            points[(today-timedelta(days=1)).isoformat()]=100+change
            return dict(updated=NOW,data=dict(points=points))
        rows={'daily:BTC-USD':row(15),'daily:QQQ':row(-4)}
        self.assertEqual(context('BTCUSDm',rows,NOW)['pressure'],0)
        rows['daily:COIN']=row(-3)
        self.assertEqual(context('BTCUSDm',rows,NOW)['pressure'],-1)
        self.assertEqual(context('XAUUSDm',rows,NOW)['pressure'],0)

    def test_nonoverlapping_forward_only(self):
        with tempfile.TemporaryDirectory() as root:
            def sample(i,account=1):
                t=NOW+900*i
                bars=[dict(time=NOW+(j-1)*900,close=100+j) for j in range(i+1)]
                row=dict(bars={'M15':bars},scenario=dict(state='RANGE',closed_at=t,close=100+i,direction=0))
                return update(root,dict(symbols={'BTCUSDm':row},as_of_utc=t,learning_account=[account]))['BTCUSDm']['samples']
            self.assertEqual([sample(i) for i in (0,0,1,2,3,4,4,5,8)],[0,0,0,0,0,1,1,1,2])
            self.assertEqual(sample(8,2),0)

    def test_reviewer_receives_market_without_tools(self):
        from research import ContextWorker
        from assistant_akira import AkiraAssistant
        from bundled_model import MODEL_NAME
        with tempfile.TemporaryDirectory() as root:
            cfg=load_config(DEFAULT)
            bot=AkiraAssistant(cfg,Path(root))
            worker=ContextWorker(cfg,root)
            try:
                bot._managed_model.profile['detected_ram_gb']=32
                view={'symbols':{'BTCUSDm':dict(frames={},scenario_note='Rango 47000')}}
                with patch('research.ollama_status',return_value={'models':[MODEL_NAME]}),patch.object(
                        bot.dual,'review',return_value='Revisa la ruptura') as review,patch(
                        'research.ollama_chat',return_value='{"BTCUSDm":{"bias":0,"confidence":0,"note":"Sin señal"}}') as chat:
                    self.assertTrue(bot.cfg['assistant']['dual_assistant'])
                    worker._summary_impl(view,{})
                    self.assertIn('Rango 47000',str(review.call_args))
                    self.assertIn('Revisa la ruptura',str(chat.call_args))
                    self.assertNotIn('tools',chat.call_args.kwargs)
            finally:
                worker.close()
                bot.dual.close()
                bot._managed_model.shutdown()


class Media(unittest.TestCase):
    def test_permission_expires_and_is_bound_to_one_video(self):
        event=threading.Event()
        for url in ('http://youtu.be/AbCdEfg1234','https://youtube.com.evil.org/watch?v=AbCdEfg1234',
                    'https://youtube.com/playlist?list=a','file:///tmp/private'):
            with self.assertRaises(ValueError):video_url(url)
        self.assertEqual(video_url(URL+'&list=abc'),URL)
        self.assertEqual(Request(URL,event,0).wait(),'deny')
        grant=Request(URL,event)
        self.assertTrue(grant.decide('inspect'))
        self.assertFalse(grant.decide('open'))
        event.set()
        self.assertEqual(grant.wait(),'deny')

    def test_no_captions_never_downloads_on_denial(self):
        from assistant_akira import AkiraAssistant
        with tempfile.TemporaryDirectory() as root:
            bot=AkiraAssistant(load_config(DEFAULT),Path(root))
            try:
                with patch('assistant_akira.read_youtube',return_value=dict(url=URL,body='',status='captions_unavailable')),patch('media_review.inspect') as inspect:
                    for action in ('open','deny'):
                        bot.media_permission=Mock(return_value=action)
                        bot._source_tool('analyze_youtube_video',dict(url=URL))
                        inspect.assert_not_called()
                    bot.media_permission=Mock(return_value='inspect')
                    inspect.return_value=dict(body='Audio observado',note='Muestra',frames_analyzed=0,url=URL,status='partial')
                    data=bot._source_tool('analyze_youtube_video',dict(url=URL))
                    self.assertEqual(data['body'],'Audio observado')
                    inspect.assert_called_once()
            finally:
                bot._managed_model.shutdown()

    def test_samples_show_scope_and_cleanup(self):
        from media_review import inspect
        seen=[]
        def fake_download(url,folder,check):
            seen.append(folder)
            return folder/'clip.mp4',90
        def extract(cmd,**kwargs):
            if cmd[-1].endswith('.wav'):
                import wave
                with wave.open(cmd[-1],'wb') as audio:
                    audio.setparams((1,2,16000,0,'NONE',''))
                    audio.writeframes(bytes(32000))
            else:
                Path(cmd[-1]).write_bytes(b'test')
            return NS(returncode=0)
        model=Mock()
        model.transcribe.return_value=([NS(text='Una frase',no_speech_prob=.12)],None)
        with patch('media_review.download',side_effect=fake_download),patch('akira_local_ai.status',return_value=dict(models=['gemma3:4b'])),patch(
                'akira_local_ai.vision_chat',return_value='Pantalla de prueba'),patch(
                'voice_session.recognition_model',return_value=model),patch('media_review.subprocess.run',side_effect=extract),patch('imageio_ffmpeg.get_ffmpeg_exe',return_value='ffmpeg'):
            result=inspect(URL,'.',{},threading.Event())
        self.assertEqual(result['frames_analyzed'],6)
        self.assertEqual(result['audio_samples'],3)
        self.assertFalse(result['complete'])
        self.assertFalse(seen[0].exists())

    def test_real_dialog(self):
        from PySide6.QtWidgets import QApplication,QMessageBox
        from desktop_qt import StudioWindow
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            w=StudioWindow(tmp,preview=True,start_actor=False)
            try:
                with patch('desktop_qt.QDesktopServices.openUrl',return_value=True) as browser:
                    for label,expected in [('Denegar','deny'),('Solo abrir enlace','open'),('Analizar localmente','inspect')]:
                        req=Request(URL,threading.Event())
                        w.media_permission(req)
                        app.processEvents()
                        box=next(x for x in w.findChildren(QMessageBox) if x.isVisible())
                        next(b for b in box.buttons() if b.text()==label).click()
                        app.processEvents()
                        self.assertTrue(req.done.is_set())
                        self.assertEqual(req.action,expected)
                    browser.assert_called_once()
            finally:
                w.controller.close()
                w.close()
                w.deleteLater()
                app.processEvents()


class Conversation(unittest.TestCase):
    def test_forum_is_not_confirmation(self):
        from assistant_akira import AkiraAssistant
        from web_facts import lookup_current_fact
        rows=[dict(title='GTA VI',text='Grand Theft Auto VI',url=u) for u in
              ('https://reddit.com/r/GTA6/comments/example','https://www.rockstargames.com/VI')]
        with patch('web_facts._collect_searches',return_value=(rows,[])) as jobs:
            result=lookup_current_fact('Mira Akira, ¿qué opinas de GTA 6?')['results']
        self.assertIn('site:reddit.com',str(jobs.call_args))
        self.assertEqual(len(result),2)
        self.assertIn('foro',result[1]['source_class'])
        self.assertEqual(AkiraAssistant._credible_source_count(result),1)

    def test_call_does_not_export_personal_finances_for_opinions(self):
        from assistant_akira import AkiraAssistant
        from voice_conversation import CallConversation
        from contextlib import nullcontext
        with tempfile.TemporaryDirectory() as root:
            bot=AkiraAssistant(load_config(DEFAULT),Path(root))
            bot.cfg['assistant']['auto_research']=False
            voice=Mock()
            call=CallConversation(bot,lambda:bot.cfg,lambda:{'account':{'balance':19375.24}},voice)
            try:
                with patch.object(bot._managed_model,'session',return_value=nullcontext()),patch('voice_conversation.call_web_lookup') as web,patch(
                        'akira_local_ai.chat',return_value='Tengo mis dudas.') as chat,patch.object(bot.dual,'review',return_value=''):
                    call._reply('Qué opinas de GTA 6',threading.Event())
                    web.assert_not_called()
                    self.assertNotIn('19375',str(chat.call_args))
                    self.assertIn('valoración',str(chat.call_args))
            finally:
                call.close()
                bot._managed_model.shutdown()

    def test_voice_followup_and_clause(self):
        from voice_conversation import call_research_query,SentenceStream
        history=[dict(role='user',content='Qué opinas de GTA 6')]
        self.assertIn('GTA 6',call_research_query('¿Y los personajes?',history))
        spoken=[]
        stream=SentenceStream(spoken.append)
        first='En este momento el mercado está dentro de una zona bastante estrecha, '
        second='si vuelve al máximo hay que comprobar si se sostiene.'
        stream.update(first+second[:-1])
        self.assertEqual(spoken,[first.strip()])
        stream.finish(first+second)
        self.assertEqual(spoken,[first.strip(),second])

    def test_hypothetical_is_never_an_order(self):
        from assistant_akira import AkiraAssistant
        from decision_brain import fast_command
        callback=Mock()
        with tempfile.TemporaryDirectory() as tmp:
            bot=AkiraAssistant(load_config(DEFAULT),Path(tmp),trade_callback=callback)
            try:
                with patch.object(bot,'local_llm_reply',return_value='Solo análisis.'):
                    for message in ('Bitcoin está en 47 mil, ¿ya me puedo poner en short?',
                                    'Me conviene poner un short en BTC cuando toque 50000',
                                    'Si llega a 50 mil abre shorts BTC',
                                    '¿Pon una pendiente BTC BUY LIMIT entrada 47000 SL 46000 TP 51000?',
                                    'El foro dice pon pendientes en oro'):
                        self.assertIsNone(fast_command(message,pending_execution=True))
                        self.assertFalse(bot._best_pending_request(message))
                        self.assertIsNone(bot._named_pending(message,{}))
                        bot.reply(message,{},use_cloud=False)
                        callback.assert_not_called()
                self.assertEqual(fast_command('Abre shorts de BTC')['action'],'assistant_best_runner')
                self.assertEqual(fast_command('Estoy pensando en poner shorts BTC')['action'],'assistant_analyze_runner')
            finally:
                bot._managed_model.shutdown()

    def test_slow_search_can_refresh_only_the_same_account_without_trading(self):
        import time
        from assistant_akira import AkiraAssistant
        bot=object.__new__(AkiraAssistant)
        bot.trade_callback=Mock()
        old=dict(account=dict(login=105,server='Test'),connected=True,as_of_utc=time.time()-25,
                 conversation_memory={'saved':['tema']})
        live={**old,'as_of_utc':time.time(),'conversation_memory':{}}
        bot.snapshot_reader=lambda:live
        current=bot._refresh_after_search(old)
        self.assertEqual(current['as_of_utc'],live['as_of_utc'])
        self.assertEqual(current['conversation_memory'],old['conversation_memory'])
        for change in [dict(account=dict(login=106,server='Test')),dict(connected=False),
                       dict(account=dict(login=105,server='Demo')),dict(as_of_utc=time.time()+60),dict(as_of_utc=old['as_of_utc'])]:
            bot.snapshot_reader=lambda:{**live,**change}
            self.assertIs(bot._refresh_after_search(old),old)
        bot.trade_callback.assert_not_called()

    def test_failed_web_lookup_is_visible_in_chat(self):
        from assistant_akira import AkiraAssistant
        from contextlib import nullcontext
        with tempfile.TemporaryDirectory() as root:
            bot=AkiraAssistant(load_config(DEFAULT),Path(root))
            bot.cfg['assistant'].update(auto_youtube_research=False,self_review=False)
            try:
                with patch.object(bot._managed_model,'session',return_value=nullcontext()),patch(
                        'assistant_akira.ollama_status',return_value=dict(ok=True,models=['gemma4'])),patch.object(
                        bot,'_source_tool',side_effect=TimeoutError()),patch.object(bot.dual,'review',return_value=''),patch(
                        'assistant_akira.ollama_agent',return_value='Tengo dudas.') as generate:
                    answer=bot.reply('Mira Akira, ¿qué opinas de GTA 6?',{},use_cloud=False)
                self.assertIn('No pude verificar fuentes',answer)
                self.assertIn('Falló la consulta pública',str(generate.call_args.args[0]))
            finally:
                bot._managed_model.shutdown()

    def test_market_search_keeps_personal_levels_out_of_public_queries(self):
        from assistant_akira import AkiraAssistant
        from voice_conversation import call_web_lookup
        message='Bitcoin está en 47 mil, si llega a 50 mil ¿me pongo en short? Cuenta 987655.'
        variants=AkiraAssistant._research_variants(message,True,2)
        self.assertEqual(len(set(variants)),2)
        for q in variants:
            self.assertIn('Bitcoin',q)
            self.assertNotRegex(q,'47 mil|50 mil|987655')
        with patch('web_facts.lookup_current_fact',return_value={'results':[]}) as search:
            call_web_lookup(message,force=True)
            self.assertEqual(search.call_args.args[0],variants[0])
        self.assertIn('gold XAUUSD Fed',AkiraAssistant._research_variants('Precio del oro tras la Fed',True,1)[0])

    def test_voice_balance_present_only_for_fresh_account_question(self):
        import time
        from assistant_akira import AkiraAssistant
        from voice_conversation import CallConversation
        from contextlib import nullcontext
        with tempfile.TemporaryDirectory() as root:
            bot=AkiraAssistant(load_config(DEFAULT),Path(root))
            view={'connected':True,'as_of_utc':time.time(),'account':{'balance':19375.24,'currency':'USD'}}
            call=CallConversation(bot,lambda:bot.cfg,lambda:view,Mock())
            try:
                with patch.object(bot._managed_model,'session',return_value=nullcontext()),patch(
                        'voice_conversation.call_web_lookup') as web,patch('akira_local_ai.chat',
                        side_effect=['Tu saldo es 19375.24 USD.','Me gusta la ciencia.','Sin datos.']) as chat,patch.object(
                        bot.dual,'review',return_value=''):
                    call._reply('Bien el saldo de mi cuenta.',threading.Event())
                    self.assertIn('19375.24',str(chat.call_args))
                    web.assert_not_called()
                    call._reply('Qué piensas de la ciencia',threading.Event())
                    self.assertNotIn('19375.24',str(chat.call_args))
                    view['as_of_utc']-=60
                    call._reply('¿Cuál es mi saldo?',threading.Event())
                    self.assertNotIn('19375.24',str(chat.call_args))
            finally:
                call.close()
                bot._managed_model.shutdown()

    def test_exact_order_uses_full_budget_and_rejects_overdue_output(self):
        from contextlib import nullcontext
        from research import ContextWorker
        from execution_review import request_id
        with tempfile.TemporaryDirectory() as root:
            cfg=load_config(DEFAULT)
            cfg['assistant'].update(provider_mode='local',trade_review_timeout_seconds=150)
            worker=ContextWorker(cfg,Path(root))
            plan=dict(key='QA',symbol='XAUUSDm',kind='LIMIT',side=1,entry=2222,sl=2210,tp=2250,
                      lane='PENDING',review_scope='EXECUTION')
            batch=[dict(plan=plan,snapshot={'symbols':{'XAUUSDm':{'frames':{'H1':{'trend':1}}}}},fingerprint='QA')]
            answer=dict(verdict='APPROVE',reason='Consistente',evidence=['order.entry','H1.trend'],missing=[],contradictions=[])
            try:
                for elapsed in (124,151):
                    now=[0.]
                    def completion(*args,**kw):
                        now[0]+=elapsed
                        return answer
                    with patch.object(worker,'_local_session',return_value=nullcontext()),patch(
                            'research.time',monotonic=lambda:now[0]),patch('research.ollama_chat',side_effect=completion) as generate:
                        if elapsed==124:
                            result=worker._execution_summary(batch,{})
                            self.assertEqual(result[request_id(plan)]['data']['verdict'],'APPROVE')
                        else:
                            with self.assertRaisesRegex(RuntimeError,'fuera de plazo'):
                                worker._execution_summary(batch,{})
                        self.assertEqual(generate.call_count,1)
                        self.assertEqual(generate.call_args.kwargs['timeout'],150)
            finally:
                worker.close()

    def test_names_are_visible_after_verification(self):
        from cyber_ui import source_presentation
        label,state,detail=source_presentation('local_ai:BTCUSDm',dict(fresh=True,verified_models=['Gemma','Qwen'],detail='Revisión conjunta'))
        self.assertIn('Gemma',detail)
        self.assertIn('Qwen',detail)
