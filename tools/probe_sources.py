"""Public Internet integration gate; never connects to a trading account."""
import json
from akira.current_news import public_news


def main():
    failed=[]
    for query in ('bitcoin','"gold price"'):
        diagnostic={}
        try:
            rows=public_news(query,diagnostic);print(json.dumps({'topic':query,'status':'CURRENT_HEADLINES','sources':rows[:2],'diagnostic':diagnostic},ensure_ascii=True),flush=True)
        except Exception as exc:
            failed.append(query);print(json.dumps({'topic':query,'status':'FAILED','diagnostic':diagnostic,'error':str(exc)},ensure_ascii=True),flush=True)
    if failed:raise RuntimeError('Public-source gate failed: '+str(failed))


if __name__=='__main__':main()
