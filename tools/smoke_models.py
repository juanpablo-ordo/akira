"""Run real CPU inference in the build against both bundled models; no market connection."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time,json
from akira.model_control import LocalModel
from akira.assistant import local_chat
def main():
    root=Path("dist/AKIRA/components");exe=next((root/"cpu").rglob("llama-server.exe"))
    for name,slots in (("qwen2.5-1.5b-instruct-q4_k_m.gguf",2),("gemma-4-E2B-it-Q4_K_M.gguf",1)):
        rt=LocalModel();rt.launch(exe,root/name,threads=4,context=2048,layers=0,slots=slots)
        try:
            deadline=time.monotonic()+180
            while not rt.healthy():
                if rt.proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError("Model not healthy: "+name+" "+str(rt.diagnostic()))
                time.sleep(1)
            def probe(i):
                t=time.monotonic()
                answer=local_chat("¿Es 2 + 2 igual a 4? Devuelve un objeto JSON con la clave ok y el resultado booleano.",{},name,json_mode=True,schema={"type":"object","properties":{"ok":{"type":"boolean"}},"required":["ok"],"additionalProperties":False})
                parsed=json.loads(answer)
                if not isinstance(parsed,dict) or parsed.get("ok") is not True:raise RuntimeError("Malformed generation: "+name)
                return round(time.monotonic()-t,2)
            with ThreadPoolExecutor(max_workers=slots) as pool:times=list(pool.map(probe,range(slots)))
            # Same conversational route used by the chat, not only structured trading reviews.
            reply=local_chat("Hola, salúdame brevemente en español.",{"personality":"AMIGABLE"},name)
            if not isinstance(reply,str) or not reply.strip():raise RuntimeError("Empty chat response: "+name)
            print(json.dumps({"model":name,"slots":slots,"latencies":times,"chat_reply":reply[:160],"status":"GENERATION_OK"}),flush=True)
        except Exception:
            print(json.dumps({"model":name,"diagnostic":rt.diagnostic()},ensure_ascii=True),flush=True)
            raise
        finally:rt.stop()
if __name__=="__main__":main()
