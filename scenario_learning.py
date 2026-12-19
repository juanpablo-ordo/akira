"""One forward observation per hour and instrument. Never feeds the order gateway."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import math
import sqlite3


def update(root,snapshot):
    path=Path(root)/'state'/'scenario_learning.sqlite3'
    path.parent.mkdir(exist_ok=True,parents=True)
    key=hashlib.sha256(json.dumps(snapshot.get('learning_account') or [],default=str).encode()).hexdigest()
    output={}
    with closing(sqlite3.connect(path,timeout=2)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS observations(
            account TEXT, symbol TEXT, at INTEGER, regime TEXT, direction INTEGER,
            price REAL, change REAL, PRIMARY KEY (account,symbol,at))''')
        for symbol,row in snapshot.get('symbols',{}).items():
            setup=row.get('scenario') or {}
            stamp=setup.get('closed_at')
            if not stamp or not 0<=snapshot['as_of_utc']-stamp<900:
                continue
            bars={b['time']+900:b['close'] for b in row.get('bars',{}).get('M15',[])
                  if b['time']+900<=stamp and math.isfinite(b['close']) and b['close']>0}
            if bars.get(stamp)!=setup['close']:
                continue
            args=(key,symbol)
            pending=db.execute('SELECT at,price FROM observations WHERE account=? AND symbol=? AND change IS NULL',args).fetchall()
            for at,price in pending:
                if all(at+i*900 in bars for i in range(1,5)):
                    db.execute('UPDATE observations SET change=? WHERE account=? AND symbol=? AND at=?',
                               (100*(bars[at+3600]/price-1),*args,at))
            last=db.execute('SELECT max(at) FROM observations WHERE account=? AND symbol=?',args).fetchone()[0]
            if last is None or stamp-last>=3600:
                db.execute('INSERT OR IGNORE INTO observations VALUES(?,?,?,?,?,?,NULL)',
                           (*args,stamp,setup['state'],setup['direction'],setup['close']))
                db.execute('DELETE FROM observations WHERE account=? AND symbol=? AND at<?',(*args,stamp-365*86400))
            n,avg,up=db.execute('''SELECT count(*),avg(change),sum(change>0) FROM observations
                WHERE account=? AND symbol=? AND regime=? AND direction=? AND change IS NOT NULL AND at+3600<=?''',
                (*args,setup['state'],setup['direction'],stamp)).fetchone()
            detail=f"Historial {setup['state']} a 1 h · {n} observaciones."
            if n>=30:
                detail+=f' {up} subidas. Variación media {avg:+.2f}% antes de costes. No mide ganancias.'
            else:
                detail+=' Muestra insuficiente para resumir resultados.'
            output[symbol]=dict(state=setup['state'],direction=setup['direction'],samples=n,detail=detail)
    return output
