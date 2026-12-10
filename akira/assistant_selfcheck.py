"""Exercise the installed GUI's real cold-start and conversation, without an account."""
import json,time,tempfile,sys
from pathlib import Path


def check(window_class,app):
    from .connected_assistant import normalized
    result={};started=time.monotonic()
    with tempfile.TemporaryDirectory() as root:
        w=window_class(root)
        if '--component-root' in sys.argv:w.validation_component_root=Path(sys.argv[sys.argv.index('--component-root')+1]).resolve()
        # No broker connection, microphone or trading. Keep UI/model-health timers.
        for timer in (w.cycle,w.research_timer,w.protect_timer,w.internet_timer):timer.stop()
        w.reference_controller.timer.stop();w.model_preference.setCurrentText('GEMMA');w.gpu_layers.setValue(0);w.context_size.setCurrentText('1024');w.cpu_threads.setValue(4)
        def wait_turn(count,seconds=180):
            deadline=time.monotonic()+seconds
            while len(w.conversations.turns)<count:
                app.processEvents();time.sleep(.025)
                if time.monotonic()>deadline:raise AssertionError('GUI conversation timeout: '+w.chat_status.text()+' '+str(w.runtime.diagnostic()))
            return w.conversations.turns[-1][1]
        try:
            w.prompt.setText('Recuerda este dato de la conversación: mi color es AZUL. Confirma el color brevemente.')
            w.ask();assert w.pending_chat is not None,'Cold-start message was discarded'
            first=wait_turn(2);assert 'azul' in normalized(first),first
            result['cold_start_seconds']=round(time.monotonic()-started,2);result['first_reply']=first[:250]
            w.prompt.setText('¿Cuál era mi color? Responde con el color que te dije, sin inventar otro.');w.ask()
            second=wait_turn(4);assert 'azul' in normalized(second),second
            result['memory_reply']=second[:250]
            w.prompt.setText('¿Cuál es la capital de Japón? Responde sólo con el nombre de la ciudad.');w.ask()
            general=wait_turn(6)
            assert any(word in normalized(general) for word in ('tokio','tokyo')),general
            result['general_reply']=general[:180]
            w.internet_assistant.setChecked(True);w.prompt.setText('Consulta las noticias de Bitcoin de hoy. Distingue titulares y datos confirmados.');w.ask()
            third=wait_turn(8)
            assert 'Fuentes consultadas:' in third or 'sin resultados verificables' in third,third
            result['internet_status']='CURRENT_HEADLINES' if 'Fuentes consultadas:' in third else 'DEGRADED_EXPLICIT'
            result['internet_reply']=third[-900:]
            assert result['internet_status']=='CURRENT_HEADLINES','Live-source check failed: '+third
            assert not w.demo.armed and not w.auto.enabled and not w.snapshot
            result['status']='GUI_ASSISTANT_OK';result['seconds']=round(time.monotonic()-started,2)
            if '--check-report' in sys.argv:
                report_path=Path(sys.argv[sys.argv.index('--check-report')+1])
                w.show()
                w.tabs.setCurrentIndex(0)
                w.reference_controller.tick()
                app.processEvents()
                assert w.model_ready and w.home_summary.text()=='Lista para conversar'
                for tab,caption in ((0,'inicio'),(6,'chat')):
                    w.tabs.setCurrentIndex(tab)
                    app.processEvents()
                    target=report_path.with_name(report_path.stem+'-'+caption+'.png')
                    assert w.grab().save(str(target)),str(target)
                report_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(result,ensure_ascii=True),flush=True)
            return result
        finally:
            w.pending_chat=None;w.background.setChecked(False);w.exiting=True;w.close();app.processEvents()
