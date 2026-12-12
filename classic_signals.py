"""Adapt Studio 0.5.9 hypotheses to the existing classic planner and risk gates."""
from functools import lru_cache
from studio059.core import FRAMES, Profile
from studio059.market import Bar
from studio059.strategies import proposals


@lru_cache(maxsize=64)
def signals(symbol, name, closed):
    span = FRAMES[name]
    bars = tuple(Bar(b.time, b.open, b.high, b.low, b.close, b.volume) for b in closed)
    return proposals(symbol, Profile(frame=name), 1, bars, closed[-1].time+span)


def pending_setups(symbol, frames):
    from strategy import Setup
    if symbol not in ('BTCUSDm', 'XAUUSDm') or 'M1' not in frames:
        return []
    now = frames['M1'].bars[-1].time+60
    result = []
    for name, span in FRAMES.items():
        current = frames.get(name)
        if current is None or len(current.bars) < 50:
            continue
        stamp = current.bars[-1].time
        if not 0 <= now-(stamp+span) < span:
            continue
        try:
            choices = signals(symbol, name, current.bars[-80:])
        except ValueError:
            continue
        for p in choices:
            if p.kind == 'RUNNER' or now >= p.expires:
                continue
            result.append(Setup(f'STUDIO:{name}:{p.kind}:{p.side}:{stamp}', p.side, 'PENDING',
                                p.kind, p.entry, p.stop, p.target, frames['M1'].atr,
                                70+min(10.,(p.target-p.entry)/(p.entry-p.stop)), stamp,
                                f'Estructura {name}, modelo técnico 0.5.9 · {p.kind}',
                                name, current.atr))
    return result


def runner_candidates(symbol,frames,quote):
    from strategy import Plan
    result=[]
    for name,span in FRAMES.items():
        current=frames.get(name)
        if current is None or len(current.bars)<50:continue
        stamp=current.bars[-1].time
        if not 0<=quote.time-(stamp+span)<span:continue
        try:choices=signals(symbol,name,current.bars[-80:])
        except ValueError:continue
        for proposal in choices:
            if proposal.kind!='RUNNER' or quote.time>=proposal.expires:continue
            entry=quote.ask if proposal.side==1 else quote.bid
            if proposal.side*(entry-proposal.stop)<=0 or proposal.side*(proposal.target-entry)<=0:continue
            reason=f'Continuación Studio {name}, velas cerradas; ejecución por el motor clásico'
            plan=Plan(symbol,f'STUDIO:RUN:{name}:{proposal.side}:{stamp}',proposal.side,
                      'RUNNER','MARKET',entry,proposal.stop,proposal.target,current.atr,
                      75.,reason,stamp,horizon_atr=current.atr,signal_timeframe=name,signal_atr=current.atr)
            result.append((plan,reason))
    return result
