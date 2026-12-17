"""Exercise both real GGUFs in Windows CI with the packaged CPU server."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

from akira_local_ai import chat
from akira_model_runtime import ManagedLlamaProcess
from bundled_model import MODEL_NAME
from dual_assistant import DualAssistant,QWEN_NAME
from installer.smoke_local_ai import sha256
from settings import load_config


def run(server,folder):
    root=Path(folder)/'dual_check'
    cpu=root/'local_ai'/'cpu'
    shutil.copytree(Path(server).parent,cpu,dirs_exist_ok=True)
    model=Path(folder)/MODEL_NAME
    qwen=cpu.parent/QWEN_NAME
    line=next(s for s in Path('installer/akira.iss').read_text(encoding='utf-8-sig').splitlines() if QWEN_NAME in s)
    url=re.search(r'Source: "(https://huggingface\.co/[^"]+)"',line)
    expected=re.search(r'Hash: "([0-9a-f]{64})"',line)[1]
    subprocess.run(['curl.exe','-fsSL','--retry','3','--max-time','300','-o',str(qwen),url[1]],check=True)
    if sha256(qwen)!=expected:
        raise RuntimeError('Qwen no coincide con el instalador')
    cfg=load_config({})['assistant']
    cfg.update(local_runtime_model=str(model),local_runtime_exe=str(cpu/'llama-server.exe'),local_runtime_enabled=True)
    primary=ManagedLlamaProcess(cfg,log_root=root)
    primary._force_cpu=True
    pair=DualAssistant(root)
    cancel=threading.Event()
    question='Compara la lluvia y la nieve en una frase breve en español.'
    messages=[dict(role='user',content=question)]
    try:
        with primary.session(cfg['local_endpoint'],{'model_use_gpu':False},cancel):
            start=time.monotonic()
            draft=pair.review(primary,cfg,question,[],cancel,45,False)
            messages[-1]['content']='Revisión preliminar: '+draft+'\nPregunta: '+question
            if not getattr(pair.turn,'reviewer',''):
                raise RuntimeError('No se recibió una segunda opinión')
            seconds=time.monotonic()-start
            answer=chat(messages,MODEL_NAME,cfg['local_endpoint'],timeout=90,think=False,cancel_event=cancel,
                        options={'temperature':0,'num_predict':130})
            if (not answer.strip() or primary.last_generated_model!=MODEL_NAME or
                    pair.runtime.last_generated_model!=QWEN_NAME or len(messages[-1]['content'])<=len(question)):
                raise RuntimeError('Falta evidencia de generación con los dos modelos')
            result={'primary':primary.last_generated_model,'reviewer':pair.runtime.last_generated_model,
                    'review_seconds':round(seconds,2),'answer':answer}
            print(json.dumps(result,ensure_ascii=False))
            Path('diagnostics/DUAL_ASSISTANT.json').write_text(json.dumps(result),encoding='utf-8')
    finally:
        pair.close()
        primary.shutdown()


if __name__=='__main__':
    run(sys.argv[1],os.environ['RUNNER_TEMP'])
