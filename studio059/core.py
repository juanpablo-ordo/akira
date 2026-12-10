"""New deterministic core. No broker side effects."""
from dataclasses import dataclass, field
from math import isfinite, floor
from threading import RLock,Event
from typing import Callable
from uuid import uuid4

SYMBOLS = ("BTCUSDm", "XAUUSDm")
FRAMES = {"M15": 900, "M30": 1800, "H1": 3600, "H4": 14400}

def finite(x):
    return type(x) in (int, float) and isfinite(x)

@dataclass(frozen=True)
class Profile:
    enabled: bool = True
    risk_usd: float = 2.0
    min_rr: float = 1.8
    breakeven_r: float = 1.0
    trail_r: float = 1.5
    trail_atr: float = 1.5
    offset_usd: float = 0.0
    frame: str = "M30"
    pending_only: bool = False
    strategy: str = "ADAPTIVE"
    lot_mode: str = "automatic"
    fixed_lot: float = 0.01
    lot_cap: float = 0.0
    risk_pct: float = 0.0
    partial_pct: float = 0.0
    partial_at_r: float = 2.0
    extend_atr: float = 0.0
    volatility_guard: bool = False
    adaptive_rank: bool = False
    carry_usd_per_lot_day: float = 0.0
    carry_budget_days: float = 3.0
    symbol_daily_loss: float = 0.0
    symbol_exposure_cap: float = 0.0
    extra_frames: tuple = ()
    runner_budget_pct: float = 100.0
    min_net_goal: float = 0.0
    max_positions: int = 1
    max_pending: int = 1
    streak_limit: int = 0
    streak_pause_hours: float = 6.0
    min_hold_bars: int = 1
    structural_trail: bool = False
    pending_runner: bool = False
    capital_pct: float = 100.0
    broker_swap: bool = False
    lock_profit_r: float = 0.0

    def __post_init__(self):
        for v,lo,hi in ((self.max_positions,1,4),(self.max_pending,0,4),(self.streak_limit,0,20),(self.min_hold_bars,1,8)):
            if type(v) is not int or not lo<=v<=hi:raise ValueError("Límites enteros inválidos")
        if type(self.structural_trail) is not bool or type(self.pending_runner) is not bool or type(self.broker_swap) is not bool:raise ValueError("Protección inválida")
        if not isinstance(self.extra_frames,(list,tuple)) or any(f not in FRAMES for f in self.extra_frames):raise ValueError("Temporalidades adicionales inválidas")
        object.__setattr__(self,"extra_frames",tuple(f for f in FRAMES if f in self.extra_frames and f!=self.frame))
        if type(self.enabled) is not bool or type(self.pending_only) is not bool or type(self.volatility_guard) is not bool or type(self.adaptive_rank) is not bool:
            raise ValueError("Booleanos inválidos")
        for val, lo, hi in ((self.risk_usd, 0.01, 1e6), (self.min_rr, 1, 10),
                            (self.breakeven_r, 0.1, 10), (self.trail_r, 0.1, 15),
                            (self.trail_atr, 0.1, 10), (self.offset_usd, 0, 1e6),(self.partial_pct,0,75),(self.partial_at_r,1,10),(self.extend_atr,0,1.5),(self.carry_usd_per_lot_day,0,100000),(self.carry_budget_days,0,30),(self.symbol_daily_loss,0,1e6),(self.symbol_exposure_cap,0,1e6),(self.runner_budget_pct,1,100),(self.min_net_goal,0,1e6),(self.streak_pause_hours,1,72),(self.capital_pct,0.01,100),(self.lock_profit_r,0,2)):
            if not finite(val) or not lo <= val <= hi:
                raise ValueError("Parámetro fuera de rango")
        if self.strategy not in ("ADAPTIVE","PENDINGS","RUNNER") or self.lot_mode not in ("automatic","fixed"):raise ValueError("Estrategia o modo de lote inválido")
        if not all(finite(x) for x in (self.fixed_lot,self.lot_cap,self.risk_pct)) or not .001<=self.fixed_lot<=100 or not 0<=self.lot_cap<=100 or not 0<=self.risk_pct<=100:raise ValueError("Perfil de lote o porcentaje inválido")
        if self.trail_r < self.breakeven_r or self.frame not in FRAMES:
            raise ValueError("Trailing o temporalidad inválidos")

@dataclass(frozen=True)
class Proposal:
    symbol: str
    revision: int
    side: int
    entry: float
    stop: float
    target: float
    expires: float
    kind: str = "RUNNER"
    id: str = field(default_factory=lambda: uuid4().hex)
    frame: str = ""
    def __post_init__(self):
        if self.symbol not in SYMBOLS or type(self.side) is not int or self.side not in (-1, 1):
            raise ValueError("Símbolo o dirección inválidos")
        if self.frame and self.frame not in FRAMES:raise ValueError("Marco inválido")
        if self.kind not in ("RUNNER", "LIMIT", "STOP"):
            raise ValueError("Tipo inválido")
        if not all(finite(x) and x > 0 for x in (self.entry, self.stop, self.target, self.expires)):
            raise ValueError("Niveles inválidos")
        if self.side*(self.entry-self.stop) <= 0 or self.side*(self.target-self.entry) <= 0:
            raise ValueError("SL/TP no coherentes")
    @property
    def rr(self):
        return (self.target-self.entry)/(self.entry-self.stop)

@dataclass(frozen=True)
class Review:
    proposal_id: str
    symbol: str
    revision: int
    verdict: str
    valid_until: float
    evidence_ids: tuple[str, ...]
    def valid(self, p, now, known_evidence):
        return (self.verdict == "approve" and self.proposal_id == p.id
                and self.symbol == p.symbol and self.revision == p.revision
                and finite(self.valid_until) and now < min(self.valid_until, p.expires)
                and bool(self.evidence_ids) and set(self.evidence_ids) <= set(known_evidence))

class Core:
    def __init__(self, profiles=None, global_risk=4.0, daily_limit=None):
        if not finite(global_risk) or global_risk <= 0:
            raise ValueError("Límite global inválido")
        self._profiles = dict(profiles or {s: Profile() for s in SYMBOLS})
        if set(self._profiles) != set(SYMBOLS) or not all(isinstance(p, Profile) for p in self._profiles.values()):
            raise ValueError("Perfiles inválidos")
        self._revision = {s: 1 for s in SYMBOLS}
        self._global = global_risk
        self._daily = global_risk if daily_limit is None else daily_limit
        if not finite(self._daily) or self._daily<=0:raise ValueError("Límite diario inválido")
        self._reserved = {}
        self._cooldown = {}
        self._pause_event = Event()
        self._entry_token = Event()
        self._lock = RLock()
    def profile(self, symbol):
        with self._lock:
            return self._profiles[symbol], self._revision[symbol]
    def apply(self, symbol, profile, expected_revision):
        with self._lock:
            if self._revision[symbol] != expected_revision or not isinstance(profile, Profile):
                raise ValueError("Revisión antigua o perfil inválido")
            self._profiles[symbol] = profile
            self._revision[symbol] += 1
            return self._revision[symbol]
    def set_daily(self,value):
        if not finite(value) or not .01<=value<=1e6:raise ValueError("Límite diario inválido")
        with self._lock:
            self._daily=value
            for symbol in self._revision:self._revision[symbol]+=1
    def set_global(self,value):
        if not finite(value) or not .01<=value<=1e6:raise ValueError("Límite global inválido")
        with self._lock:
            self._global=value
            for symbol in self._revision:self._revision[symbol]+=1
    def pause(self, paused=True):
        if paused:
            self._pause_event.set();self._entry_token.set()
        elif self._pause_event.is_set():
            self._entry_token=Event();self._pause_event.clear()
    def paused(self):return self._pause_event.is_set()
    def entry_token(self):return self._entry_token
    def record_loss(self, symbol, ticket, closed_at):
        if not finite(closed_at) or closed_at <= 0:
            raise ValueError("Fecha inválida")
        with self._lock:
            prior = self._cooldown.get(symbol)
            # Wait for the next full M15 candle after the close. Never extend on replay.
            if prior and (prior[0] == ticket or closed_at <= prior[1]):
                return prior[2]
            until = (floor(closed_at/900)+2)*900
            self._cooldown[symbol] = (ticket, closed_at, until)
            return until
    def reserve(self, p, now, review, evidence, loss: Callable[[float], float],
                gain: Callable[[float], float], min_volume, step, max_volume, equity, external_risk=0.0, daily_loss=0.0, account_cap=None, symbol_loss=0.0, symbol_exposure=0.0):
        """Simulation only. loss/gain must include estimated costs in account USD."""
        with self._lock:
            profile, rev = self.profile(p.symbol)
            if self.paused() or not profile.enabled:
                return {"code": "DISABLED"}
            if not finite(now) or p.revision != rev or now >= p.expires:
                return {"code": "STALE"}
            if now < self._cooldown.get(p.symbol, (None, 0, 0))[2]:
                return {"code": "COOLDOWN"}
            if p.frame and p.frame not in (profile.frame,*profile.extra_frames):return {"code":"FRAME_DISABLED"}
            if (profile.pending_only or profile.strategy=="PENDINGS") and p.kind == "RUNNER":
                return {"code": "PENDING_ONLY"}
            if profile.strategy=="RUNNER" and p.kind!="RUNNER":return {"code":"RUNNER_ONLY"}
            if not isinstance(review, Review) or not review.valid(p, now, evidence):
                return {"code": "AI_INVALID"}
            if p.id in self._reserved:
                return {"code": "DUPLICATE"}
            if any(x[0] == p.symbol for x in self._reserved.values()):
                return {"code": "SYMBOL_OCCUPIED"}
            if not all(finite(x) and x > 0 for x in (min_volume, step, max_volume, equity)) or max_volume < min_volume:
                return {"code": "BROKER_DATA_INVALID"}
            if not finite(external_risk) or external_risk<0:return {"code":"EXPOSURE_INVALID"}
            if not finite(daily_loss) or daily_loss<0:return {"code":"DAILY_HISTORY_INVALID"}
            reserved=sum(x[1] for x in self._reserved.values())
            if daily_loss>=self._daily:return {"code":"DAILY_LOSS_LIMIT","loss":daily_loss,"limit":self._daily}
            if not all(finite(v) and v>=0 for v in (symbol_loss,symbol_exposure)):return {"code":"SYMBOL_RISK_INVALID"}
            if profile.symbol_daily_loss>0 and symbol_loss>=profile.symbol_daily_loss:return {"code":"SYMBOL_DAILY_LOSS_LIMIT","loss":symbol_loss,"limit":profile.symbol_daily_loss}
            if account_cap is None:account_cap=equity
            if not finite(account_cap) or account_cap<0:return {"code":"ACCOUNT_CAP_INVALID"}
            if profile.risk_pct>0:account_cap=min(account_cap,equity*profile.risk_pct/100)
            budget = max(0, min(account_cap,profile.risk_usd, self._global-external_risk-reserved,self._daily-daily_loss-external_risk-reserved,equity))
            budget=min(budget,max(0,equity*profile.capital_pct/100-symbol_exposure))
            if profile.max_positions>1:budget=min(budget,profile.risk_usd/profile.max_positions,max(0,profile.risk_usd-symbol_exposure))
            if p.kind=="RUNNER":budget=min(budget,profile.risk_usd*profile.runner_budget_pct/100)
            if profile.symbol_daily_loss>0:budget=max(0,min(budget,profile.symbol_daily_loss-symbol_loss-symbol_exposure))
            if profile.symbol_exposure_cap>0:budget=max(0,min(budget,profile.symbol_exposure_cap-symbol_exposure))
            if profile.lot_cap>0:max_volume=min(max_volume,profile.lot_cap)
            if max_volume<min_volume:return {"code":"LOT_CAP_BELOW_MINIMUM"}
            try:
                minimum = loss(min_volume)
                if not finite(minimum) or minimum <= 0:
                    return {"code": "BROKER_DATA_INVALID"}
                diag = {"authorized": profile.risk_usd, "effective": budget, "minimum": minimum,
                        "difference": max(0, minimum-budget), "revision": rev}
                if minimum > budget:
                    return {"code": "RISK_MIN_VOLUME", **diag}
                # Search integer steps, never round upward or change stop.
                lo, hi = 0, floor((max_volume-min_volume)/step+1e-9)
                while lo < hi:
                    mid = (lo+hi+1)//2
                    estimate = loss(round(min_volume+mid*step, 10))
                    if not finite(estimate) or estimate <= 0:
                        return {"code": "BROKER_DATA_INVALID", **diag}
                    if estimate <= budget:
                        lo = mid
                    else:
                        hi = mid-1
                volume = round(min_volume+lo*step, 10)
                if profile.lot_mode=="fixed":
                    requested=profile.fixed_lot
                    if requested<min_volume or requested>max_volume or abs((requested-min_volume)/step-round((requested-min_volume)/step))>1e-6:
                        return {"code":"FIXED_LOT_INVALID",**diag}
                    if requested>volume+1e-9:return {"code":"FIXED_LOT_RISK_EXCEEDED",**diag}
                    volume=requested
                risk, reward = loss(volume), gain(volume)
            except Exception:
                return {"code": "BROKER_CALC_FAILED"}
            if not all(finite(x) and x > 0 for x in (risk, reward)) or risk > budget:
                return {"code": "BROKER_DATA_INVALID", **diag}
            if profile.min_net_goal>0 and reward<profile.min_net_goal:return {"code":"NET_GOAL_UNREACHABLE","reward":reward,"goal":profile.min_net_goal,**diag}
            if reward/risk < profile.min_rr:
                return {"code": "RR_LOW", "rr": reward/risk, **diag}
            self._reserved[p.id] = (p.symbol, risk)
            return {"code": "SIM_RESERVED", "volume": volume, "risk": risk, "rr": reward/risk, **diag}
    def release(self, proposal_id):
        with self._lock:
            self._reserved.pop(proposal_id, None)
    def snapshot(self):
        with self._lock:
            return {"profiles": {s: vars(p).copy() for s,p in self._profiles.items()},
                    "revisions": dict(self._revision), "reserved": sum(x[1] for x in self._reserved.values()),
                    "global_limit": self._global, "daily_limit": self._daily, "paused": self.paused()}

def protective_stop(p, profile, last_stop, executable_price, atr, money_per_price, costs_usd,
                    closed_confirmation):
    """Return a tighter candidate stop or None; does not modify broker positions."""
    if not all(finite(x) for x in (last_stop, executable_price, atr, money_per_price, costs_usd)):
        return None
    if min(last_stop, executable_price, atr, money_per_price) <= 0 or costs_usd < 0 or not closed_confirmation:
        return None
    r = p.side*(executable_price-p.entry)/abs(p.entry-p.stop)
    if r < profile.breakeven_r:
        return None
    minimum_net=max(profile.offset_usd,profile.lock_profit_r*abs(p.entry-p.stop)*money_per_price)
    candidate = p.entry+p.side*(minimum_net+costs_usd)/money_per_price
    if r >= profile.trail_r:
        trail = executable_price-p.side*profile.trail_atr*atr
        if p.side*(trail-candidate) > 0:
            candidate = trail
    if p.side*(candidate-last_stop) <= 0 or p.side*(executable_price-candidate) <= 0:
        return None
    return candidate
