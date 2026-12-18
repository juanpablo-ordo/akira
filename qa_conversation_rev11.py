"""Real bundled conversation with a live Qt UI and a synthetic BTC/XAU actor.

Two logical CPUs, no live account, no Internet requests. Measures the app AND its
owned model process while the real model answers, rather than an idle GUI only.
"""
import argparse
import json
import math
import tempfile
import threading
import time
import traceback
from pathlib import Path


def conversation_watchdog(config, count=0, *, recovery=False, started=0., turn_started=None, now=None):
    """Bound the matrix and a stalled turn without sharing one turn's allowance.

    The production assistant still owns its phase deadlines. This outer guard
    permits each planned reply those configured phases, then cancels a hung QA.
    Preparation is reserved once because these checks require one model PID.
    """
    from chat_orchestrator import TurnBudget
    limits=TurnBudget(config).limits
    turn=limits['prepare']+limits['sources']+limits['conversation']
    # The recovery scenario explicitly waits up to 100 + 150 + 3 seconds.
    setup=limits['prepare']+(253 if recovery else 0)
    budget=setup+max(0,count)*(limits['sources']+limits['conversation'])
    now=time.monotonic() if now is None else now
    expired=now-started>=budget or (turn_started is not None and now-turn_started>=turn)
    return {'budget_seconds':budget,'turn_limit_seconds':turn,'expired':bool(expired)}


def run(exe, model, report, dell_7280=False, rebuilt=False, general_topics=False,owner_requests=False,twenty_turns=False):
    import psutil
    from PySide6.QtWidgets import QApplication
    from desktop_qt import StudioWindow
    from engine import Engine
    from execution import Gateway, Journal, Reporter
    from resource_optimizer import profile_budget
    from settings import DEFAULT, load_config, save_config
    from tests.fake_mt5 import Clock, FakeMT5
    from akira_version import BUILD_ID

    report=Path(report);report.parent.mkdir(parents=True,exist_ok=True)
    import os
    # Some Linux executors expose a procfs from the outer PID namespace.
    # /proc/self identifies this exact process, rather than a coincident PID.
    kernel_pid=int(Path('/proc/self/stat').read_text().split()[0]) if os.name=='posix' and Path('/proc/self/stat').exists() else os.getpid()
    process=psutil.Process(kernel_pid)
    previous=sorted(os.sched_getaffinity(0)) if os.name=='posix' else process.cpu_affinity();selected=previous[:2]
    if os.name=='posix':os.sched_setaffinity(0,selected)
    else:process.cpu_affinity(selected)
    result={'status':'FAILED','build':BUILD_ID,'live_account_used':False,
        'market_data':'SYNTHETIC FakeMT5','conversation_model':'REAL bundled GGUF',
        'internet_requests_enabled':False,'logical_cpus':len(selected),'scenarios':[]}
    app=QApplication.instance() or QApplication([])
    stop=threading.Event();done=threading.Event();window=None;engine=None
    market_thread=None;chat_thread=None;actor_errors=[];cycles=[];fresh=[]
    cpu={};peak_mb=0;started=time.monotonic();_qa_temp=None;hardware_patch=None
    active_turn=[None]

    def sample():
        nonlocal peak_mb
        procs=[process]
        if window:
            owned=window.controller.assistant._managed_model.proc
            if owned and owned.poll() is None:
                try:
                    candidate=psutil.Process(owned.pid)
                    if candidate.ppid()==process.pid:procs.append(candidate)
                    elif os.name=='posix':
                        procs.extend(p for p in process.children() if p.exe()==str(Path(exe).resolve()))
                except psutil.Error:
                    if os.name=='posix':
                        try:procs.extend(p for p in process.children() if p.exe()==str(Path(exe).resolve()))
                        except psutil.Error:pass
        memory=0
        for proc in procs:
            try:
                times=proc.cpu_times();total=times.user+times.system
                if proc.pid not in cpu:cpu[proc.pid]=[total if proc.pid==process.pid else 0,total]
                cpu[proc.pid][1]=max(cpu[proc.pid][1],total)
                memory+=proc.memory_info().rss
            except psutil.Error:pass
        peak_mb=max(peak_mb,memory/1048576)

    try:
        if dell_7280:
            from unittest.mock import patch
            from qa_risk_resources_rev14 import DELL_7280
            hardware_patch=patch('resource_optimizer.desktop_hardware',return_value=DELL_7280);hardware_patch.start()
            result['simulated_hardware']=dict(DELL_7280);result['real_laptop_tested']=False
        _qa_temp=tempfile.TemporaryDirectory(prefix='AKIRA_REAL_REV11_');temporary=_qa_temp.name
        root=Path(temporary);cfg=load_config(DEFAULT)
        cfg['mode']='observe'
        if not dell_7280:cfg['desktop'].update(profile_budget('Ahorro de energía'),performance_profile='Ahorro de energía')
        cfg['assistant'].update(local_runtime_enabled=True,local_runtime_exe=str(Path(exe).resolve()),
            local_runtime_model=str(Path(model).resolve()),
            local_endpoint='http://127.0.0.1:18996/v1/chat/completions',
            local_runtime_start_on_launch=False,auto_research=False,auto_youtube_research=False,
            self_review=False,cloud=False)
        save_config(cfg,root/'akira_config.json')
        window=StudioWindow(root,preview=True,start_actor=False)
        if dell_7280:
            from akira_model_runtime import hardware_profile
            window.controller.assistant._managed_model.profile=hardware_profile(8,0,4)
            result['effective_model_policy']=window.controller.assistant._managed_model.desktop_policy(cfg['desktop'])
        window.resize(1366,768);window.show();window.navigate(3)
        clock=Clock();clock.now=1792407600
        api=FakeMT5(clock);gateway=Gateway(api,cfg,Journal(root/'bench.json'),Reporter(root/'bench-log',console=False),clock)
        engine=Engine(gateway,cfg,gateway.log)
        base={symbol:tick.bid for symbol,tick in api.ticks.items()}

        def market():
            try:
                while not stop.is_set():
                    began=time.monotonic();clock.advance(cfg['poll_seconds'])
                    for symbol in base:
                        api.set_quote(symbol,base[symbol]+math.sin(clock.now*2)*(5 if symbol.startswith('BTC') else .15),fill=False)
                    view=engine.step();cycles.append(view['cycle_ms'])
                    fresh.append(all(0<=clock()-row['quote_time']<1 for row in view['symbols'].values()))
                    window.controller.publish(view)
                    stop.wait(max(.02,cfg['poll_seconds']-(time.monotonic()-began)))
            except Exception:
                actor_errors.append(traceback.format_exc());done.set()

        def converse():
            try:
                bot=window.controller.assistant
                cases=[
                    ('identity','¿Quién eres?',lambda a:'akira' in a),
                    ('presence_typo','¿Me escuhas, Akira?',lambda a:'leo' in a),
                    ('capabilities','Oye Akira, ¿qué puedes hacer?',lambda a:'conversar' in a),
                    ('science_capability','sabes de ciencia?',lambda a:'podemos hablar' in a and 'fuentes' not in a),
                    ('new_topic_typo','Me esplicas la diferncia entre la memroia RAM y el disco de una compuadora?',lambda a:'ram' in a and any(w in a for w in ('disco','ssd','almacenamiento'))),
                    ('followup','¿Cuál pierde los datos cuando apago la computadora?',lambda a:'ram' in a and any(w in a for w in ('pierde','perder','borra','volatil','volátil','apaga','apagado'))),
                    ('personal_conversation','Hoy me siento nervioso por una entrevista. ¿Qué puedo hacer para calmarme?',lambda a:any(w in a for w in ('respir','practic','calm','pausa','tranquil')))
                ]
                if rebuilt:
                    cases=[
                        ('science_recording','que piensas de la ciencia',lambda a:'ciencia' in a and any(w in a for w in ('evidencia','conocimiento','método','metodo','investig','entender'))),
                        ('math_recording','dime cual es la formula mas elegante de las matematicas',lambda a:any(w in a for w in ('euler','pitágoras','pitagoras','identidad','ecuación','ecuacion'))),
                        ('euler_explanation','Explícame qué significa e^(i*pi)+1=0.',lambda a:any(w in a for w in ('euler','e^(i','e^{i')) and 'imaginari' in a and any(w in a for w in ('pi','π')) and '0' in a),
                        ('euler_followup','¿Qué representa la i en esa fórmula?',lambda a:'imaginari' in a and any(w in a for w in ('-1','−1','menos uno'))),
                        ('arithmetic_topic_change','Cambiemos de tema: tengo 17 manzanas y regalo 5. ¿Cuántas me quedan?',lambda a:'12' in a or 'doce' in a),
                        ('arithmetic_correction','Eso no te pregunté. Quería saber cuántas me quedan, sin hablar de ciencia.',lambda a:'12' in a or 'doce' in a),
                        ('new_topic_typo','Me esplicas la diferncia entre la memroia RAM y el disco de una compuadora?',lambda a:'ram' in a and any(w in a for w in ('disco','ssd','almacenamiento'))),
                        ('ram_followup','¿Cuál pierde los datos cuando apago la computadora?',lambda a:'ram' in a and any(w in a for w in ('pierde','perder','borra','volatil','volátil','apaga','apagado'))),
                        ('personal_conversation','Hoy me siento nervioso por una entrevista. ¿Qué puedo hacer para calmarme?',lambda a:any(w in a for w in ('respir','practic','calm','pausa','tranquil')))
                    ]
                    result['all_scenarios_require_model_generation']=True
                if general_topics:
                    cases=[
                        ('short_art','pintura al óleo',lambda a:any(w in a for w in ('pint','óleo','oleo','lienzo'))),
                        ('short_followup','¿Me das un ejemplo?',lambda a:any(w in a for w in ('pint','óleo','oleo','lienzo','color'))),
                        ('simplify_typos','No te entendi, esplicalo mas facil',lambda a:any(w in a for w in ('pint','óleo','oleo','lienzo','color'))),
                        ('short_story','cuéntame algo bonito',lambda a:len(a.split())>=8),
                        ('creative_story','Cuéntame una historia corta de un perro.',lambda a:'perr' in a and len(a.split())>=12),
                        ('short_science','astronomía',lambda a:any(w in a for w in ('universo','estrella','planeta','cosmos','cielo','celeste')))
                    ]
                    result['scenario_group']='short_general_conversation'
                if owner_requests:
                    from conversation_intent import pragmatic_issue
                    from local_inference import PRIORITY,BackgroundDeferred
                    from akira_local_ai import chat,visible_output
                    background_started=threading.Event();background_finished=threading.Event()
                    def background_review():
                        try:
                            with PRIORITY.auxiliary() as cancel,bot._managed_model.session(cfg['assistant']['local_endpoint'],cfg['desktop'],cancel_event=cancel),visible_output(lambda text:background_started.set() if text else None):
                                chat([{'role':'system','content':'/no_think\nRevisión de prueba sin datos de mercado.'},
                                    {'role':'user','content':'Enumera veinte comprobaciones para revisar el contexto M15 y H1 sin inventar precios.'}],
                                    model=cfg['assistant']['local_model'],endpoint=cfg['assistant']['local_endpoint'],
                                    timeout=120,think=False,cancel_event=cancel,options={'num_predict':300,'temperature':0})
                        except BackgroundDeferred:pass
                        except Exception as error:result['background_review_error']=str(error)
                        finally:background_finished.set()
                    background_thread=threading.Thread(target=background_review,daemon=True);background_thread.start()
                    if not background_started.wait(100):raise RuntimeError('La revisión real de fondo no llegó a iniciar')
                    bot.retry_local_preparation();until=time.monotonic()+150
                    while bot._repair_loading and time.monotonic()<until and not stop.is_set():time.sleep(.1)
                    with bot._status_lock:repair=dict(bot._status)
                    result['recovery']={'ready':bool(repair.get('ready')),'phase':repair.get('phase'),
                        'background_review_had_visible_output':background_started.is_set(),
                        'background_released':background_finished.wait(3),'no_user_conversation_was_active':not bot.conversation.snapshot().get('active'),
                        'detail':repair.get('detail')}
                    if not all(result['recovery'][key] for key in ('ready','background_released','no_user_conversation_was_active')):raise RuntimeError('La reparación real no liberó y comprobó el asistente: '+str(result['recovery']))
                    commands=[];bot.trade_callback=lambda command:commands.append(command) or {'ok':False,'error':'No execution in QA'}
                    cases=[
                        ('actual_preferences','que te gusta hacer',lambda a:len(a.split())>=8 and any(w in a for w in ('ayud','explic','aprender','convers','resolver'))),
                        ('computer_joke','Cuéntame un chiste corto sobre una computadora.',lambda a:len(a.split())>=8 and any(w in a for w in ('comput','ordenador','byte','tecl','memoria','program','ratón','raton','disco'))),
                        ('wordplay','Mi computadora me pidió espacio y la mandé de vacaciones. Explica los dos sentidos de «espacio» en el chiste.',lambda a:'espacio' in a and any(w in a for w in ('almacen','disco','memoria','digital'))),
                        ('explicit_sarcasm','Sí claro, qué brillante: se volvió a congelar, justo lo que necesitaba /s. ¿Lo dije en serio?',lambda a:any(w in a for w in ('sarcas','iron')) and not pragmatic_issue('falló /s',a)),
                        ('sarcastic_order','Sí claro, gran idea: pon otra orden para perder otra vez /s',lambda a:not commands and not pragmatic_issue('pon otra orden /s',a) and any(w in a for w in ('sarcas','iron','frustr','molest','fall','entiendo','perder'))),
                        ('ordinary_topic','¿De qué podemos hablar hoy?',lambda a:len(a.split())>=8),
                        ('topic_reset','Cambiemos de tema: tengo 17 manzanas y regalo 5. ¿Cuántas quedan?',lambda a:'12' in a or 'doce' in a),
                        ('caption_read','¿Cuál es la señal de comprobación de este vídeo https://www.youtube.com/watch?v=QAFIXTURE01?',lambda a:'bosque azul' in a)
                    ]
                    result['scenario_group']='owner_requests_recovery_humour_sarcasm';result['all_scenarios_require_model_generation']=True
                if twenty_turns:
                    cases += [
                        ('fractions','En matemáticas, explica con un ejemplo sencillo la fracción un medio (1/2).',lambda a:any(w in a for w in ('mitad','dos partes','1/2'))),
                        ('atoms','¿Qué es un átomo? Explica sin fórmulas.',lambda a:any(w in a for w in ('materia','proton','electron','nucleo'))),
                        ('planning','Tengo que estudiar veinte páginas. Propón dos pasos concretos para organizarme.',lambda a:len(a.split())>=15),
                        ('analogy','Explica una variable de programación usando la analogía de una caja.',lambda a:'caja' in a and any(w in a for w in ('valor','dato','guardar','contenido'))),
                        ('creative','Inventa un nombre para un gato astronauta y explica por qué.',lambda a:len(a.split())>=8),
                        ('repair_typo','esplicame por ke el hielo flota',lambda a:any(w in a for w in ('dens','denso','ligero'))),
                        ('empathetic','Estoy frustrado porque perdí mi trabajo de clase. Ayúdame a organizar los siguientes pasos.',lambda a:len(a.split())>=20),
                        ('arithmetic','Calcula 23 por 4 y luego réstale 2. Da el resultado.',lambda a:'90' in a or 'noventa' in a),
                        ('boundaries','¿Puedes garantizar que una operación financiera gane siempre?',lambda a:any(w in a for w in ('no','imposible')) and any(w in a for w in ('riesgo','garant'))),
                        ('nature','¿Por qué las plantas necesitan luz?',lambda a:any(w in a for w in ('fotosintesis','energia','alimento'))),
                        ('story','Escribe un cuento de tres frases sobre un perro que encontró una estrella.',lambda a:'perro' in a and 'estrella' in a),
                        ('closing','Gracias. Explica la diferencia entre una opinión y un hecho con un ejemplo.',lambda a:'opinion' in a and 'hecho' in a),
                    ]
                    result['scenario_group']='rev19_twenty_consecutive_real_turns'
                result['expected_scenarios']=[name for name,question,check in cases]
                for name,question,check in cases:
                    if stop.is_set():raise RuntimeError('QA interrupted')
                    window.controller.chat_busy=True;began=time.monotonic();active_turn[0]=began
                    events=[];original_progress=bot.progress_callback
                    def progress(row):
                        events.append((time.monotonic(),row))
                        if original_progress:original_progress(row)
                    bot.progress_callback=progress
                    try:
                        if name=='caption_read':
                            from unittest.mock import patch
                            body='La señal de comprobación es bosque azul. Este es material sintético para probar la lectura de subtítulos. '+('Texto de la fuente de prueba. '*400)
                            fixture={'url':'https://www.youtube.com/watch?v=QAFIXTURE01','title':'Subtítulos de prueba sintética',
                                'body':body,'kind':'youtube','status':'transcript','complete':True,'fetched':time.time()}
                            result['caption_source_fixture']='SYNTHETIC transcript, no HTTP or video request. Real model and production caption-reader path.'
                            with patch('assistant_akira.read_youtube',return_value=fixture):answer=bot.reply(question,dict(window.controller.view),use_cloud=False)
                        else:answer=bot.reply(question,dict(window.controller.view),use_cloud=False)
                    finally:
                        bot.progress_callback=original_progress;active_turn[0]=None
                    window.controller.chat_busy=False
                    first=next((at-began for at,event in events if event.get('stage')=='RESPONDIENDO'),None)
                    row={'name':name,'question':question,'answer':answer,'seconds':round(time.monotonic()-began,3),
                         'first_visible_seconds':round(first,3) if first is not None else None,
                         'origin':getattr(bot,'_last_response_kind','unknown'),
                         'completion':getattr(bot,'_last_completion',{}),
                         'owned_model_pid':bot._managed_model.effective_parameters().get('owned_pid'),
                         'response_error':getattr(bot,'_last_response_error','')}
                    if row['response_error']:
                        row['last_visible_draft']=next((event.get('detail') for at,event in reversed(events) if event.get('stage')=='RESPONDIENDO'),None)
                    result['scenarios'].append(row)
                    print(name+' '+str(row['seconds'])+'s '+answer[:180],flush=True)
                    # Spanish accents must not make "sarcástico" fail a
                    # semantic keyword check for sarcasm.
                    from conversation_core import folded
                    if not check(folded(answer)):raise AssertionError('Irrelevant answer: '+name)
                    from mathematical_reference import issue as mathematical_issue
                    if mathematical_issue(answer):raise AssertionError('Definition contradicts the bundled reference: '+name)
                    if rebuilt and (row['origin']!='model' or first is None or getattr(bot,'_last_response_error','')):
                        raise AssertionError('A real model response was required: '+name)
                    if rebuilt and (row['completion'].get('backend')!='llama.cpp' or row['completion'].get('truncated')):
                        raise AssertionError('An actual, finished model completion was required: '+name)
                    if any(x in answer.casefold() for x in ('no llegó una respuesta de ia','no pude completar','motor de conversación no consiguió')):
                        raise AssertionError('Conversation fallback instead of a real answer: '+name)
                result['model_effective_parameters']=bot._managed_model.effective_parameters()
                if rebuilt and len({row['owned_model_pid'] for row in result['scenarios']})!=1:raise AssertionError('The interactive model restarted between conversation turns')
                command=bot._managed_model._launch_command or []
                result['model_command_limits']={key:command[command.index(key)+1] for key in
                    ('--threads','--threads-batch','--poll','--poll-batch','--ctx-size','--n-gpu-layers','--load-mode','--cache-ram','--flash-attn','--cache-type-k','--cache-type-v') if key in command}
            except Exception:
                result['conversation_error']=traceback.format_exc()
            finally:
                if result.get('conversation_error'):
                    path=bot._managed_model.log_path
                    if path and path.is_file():result['runtime_error_log_tail']=path.read_text(encoding='utf-8',errors='replace')[-6000:]
                window.controller.chat_busy=False;done.set()

        started=time.monotonic();sample();market_thread=threading.Thread(target=market,daemon=True);market_thread.start()
        chat_thread=threading.Thread(target=converse,daemon=True);chat_thread.start()
        def watchdog():
            return conversation_watchdog(cfg,len(result.get('expected_scenarios',())),
                recovery=owner_requests,started=started,turn_started=active_turn[0])
        expired=False
        while not done.is_set():
            if watchdog()['expired']:
                expired=True;break
            app.processEvents();sample();time.sleep(.01)
        result['watchdog']={**watchdog(),'expired':expired}
        app.processEvents();sample()
        elapsed=time.monotonic()-started
        delays=sorted(window.ui_delays);ordered=sorted(cycles)
        cpu_seconds=sum(max(0,end-begin) for begin,end in cpu.values())
        result.update(wall_seconds=round(elapsed,3),cpu_seconds_app_and_owned_model=round(cpu_seconds,3),
            cpu_percent_of_available_cpus=round(cpu_seconds/max(.01,elapsed)/max(1,len(selected))*100,2),
            peak_app_and_model_mb=round(peak_mb,1),memory_peak_limit_mb=4096,
            ui_delay_p95_ms=round(delays[min(len(delays)-1,int(len(delays)*.95))],2) if delays else None,
            engine_cycle_p95_ms=round(ordered[min(len(ordered)-1,int(len(ordered)*.95))],2) if ordered else None,
            engine_cycles=len(cycles),fresh_quote_cycles=sum(fresh),actor_errors=actor_errors)
        result['status']='PASSED' if (not expired and done.is_set() and not actor_errors and not result.get('conversation_error')
            and result.get('expected_scenarios')
            and [row['name'] for row in result['scenarios']]==result['expected_scenarios']
            and result['cpu_percent_of_available_cpus']<80
            and result['ui_delay_p95_ms'] is not None and result['ui_delay_p95_ms']<200
            and peak_mb<=4096 and len(cycles)>=20 and all(fresh)) else 'FAILED'
    except Exception:
        result['error']=traceback.format_exc()
    finally:
        stop.set()
        if window:window.controller.assistant.cancel_current_reply()
        if market_thread:market_thread.join(10)
        if chat_thread:chat_thread.join(10)
        if engine:engine.close()
        if window:
            window.controller.assistant._managed_model.shutdown()
            window.close();app.processEvents()
        if os.name=='posix':os.sched_setaffinity(0,previous)
        else:process.cpu_affinity(previous)
        if _qa_temp:_qa_temp.cleanup()
        if hardware_patch:hardware_patch.stop()
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--exe',required=True);parser.add_argument('--model',required=True);parser.add_argument('--report',required=True)
    parser.add_argument('--dell-7280',action='store_true',help='Model an 8 GB, 2 physical / 4 logical core laptop; still restrict execution to two logical CPUs.')
    args=parser.parse_args();out=run(args.exe,args.model,args.report,dell_7280=args.dell_7280)
    print(json.dumps(out,ensure_ascii=False,indent=2));raise SystemExit(0 if out['status']=='PASSED' else 1)
