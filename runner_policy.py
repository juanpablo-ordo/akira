"""Exit evidence uses the original entry horizon; UTC bars only."""
from trade_review import source_timeframe,PERIODS

M30_LIFETIME=3600

def m30_expiry(plan):
 return float(plan.bar_time)+1800+M30_LIFETIME if plan.key.startswith('RUN:M30:') else None

def m30_pending(symbol,frames,quote,now):
 """A closed range break, retest and second continuation close on M30."""
 from strategy import Plan
 from math import isfinite
 mid,h1,h4=(frames.get(tf) for tf in ('M30','H1','H4'))
 if mid is None or h1 is None or len(mid.bars)<12 or len(h1.bars)<3 or not isfinite(mid.atr) or mid.atr<=0:return None
 breakout,retest,last=mid.bars[-3:]
 if retest.time-breakout.time!=1800 or last.time-retest.time!=1800:return None
 close_time=last.time+1800
 if not 0<=now-close_time<=1800 or not 0<=now-(h1.bars[-1].time+3600)<=3660:return None
 atr=mid.atr
 edge_gap=max(quote.spread*1.5,atr*.06)
 for side in (1,-1):
  if side*h1.trend<.20 or (h4 and side*h4.trend<-.25):continue
  top,bottom=('high','low') if side==1 else ('low','high')
  level=side*max(side*getattr(bar,top) for bar in mid.bars[-12:-3])
  if side*(breakout.close-level)<atr*.12:continue
  if abs(getattr(retest,bottom)-level)>atr*.24 or side*(retest.close-level)<0:continue
  if side*(last.close-last.open)<atr*.24 or side*(last.close-breakout.close)<atr*.03:continue
  entry=getattr(last,top)+side*edge_gap
  if side*(entry-(quote.ask if side==1 else quote.bid))<=edge_gap*.5:continue
  stop=side*min(side*getattr(bar,bottom) for bar in (retest,last))-side*atr*.22
  distance=side*(entry-stop)
  if not atr*.35<=distance<=atr*2.1:continue
  targets=[price-side*atr*.08 for frame in (h1,h4) if frame is not None
           for price,_ in (frame.highs if side==1 else frame.lows)
           if side*(price-side*atr*.08-entry)>=2.2*distance]
  if not targets:continue
  target=min(targets,key=lambda price:side*(price-entry))
  quality=min(98.,86+max(0.,side*h1.trend-.20)*11)
  activation=max(0.,min(96.,96-17*side*(entry-(quote.ask if side==1 else quote.bid))/atr))
  return Plan(symbol,f'RUN:M30:{side}:{last.time}',side,'PENDING','STOP',entry,stop,target,atr,quality,
              'Runner M30 · ruptura cerrada, retest y continuación · objetivo H1/H4 observado',
              last.time,trigger=entry,horizon_atr=atr,activation_score=activation,quality_score=quality,
              signal_timeframe='M30',signal_atr=atr)
 return None

class RunnerExitPolicy:
 @staticmethod
 def timeframe(plan,cfg):
  if str(plan.get('key','')).startswith('RUN:M30:'):return 'M30'
  tf=source_timeframe(plan)
  return tf if cfg.get('management',{}).get('respect_entry_horizon',True) and plan.get('lane')=='PENDING' and tf in ('H1','H4','D1','W1') else 'M15'
 @classmethod
 def evaluate(cls,plan,frames,side,rr,cfg,entry_time=None,now=None):
  tf=cls.timeframe(plan,cfg);f=frames.get(tf);period=PERIODS[tf]
  out={'policy':'STRUCTURE_V2','timeframe':tf,'exit':False,'state':'NORMAL_NOISE','reason':'','origin':'PENDING' if plan.get('lane')=='PENDING' else 'DIRECT_RUNNER'}
  if f is None or len(f.bars)<4:return {**out,'state':'WAITING_CANDLE'}
  last,previous=f.bars[-1],f.bars[-2];signal_period=PERIODS.get(plan.get('signal_timeframe') or source_timeframe(plan),900)
  if last.time+period<=int(plan.get('bar_time',0))+signal_period:return out
  if entry_time is not None and last.time<float(entry_time):return out
  if now is not None and (last.time+period>now+2 or now-last.time-period>period+60):return {**out,'state':'WAITING_CANDLE'}
  anchor=min(b.low for b in f.bars[-4:-1]) if side==1 else max(b.high for b in f.bars[-4:-1])
  if side*(last.close-anchor)<-f.atr*.05:return {**out,'exit':True,'state':'STRUCTURAL_INVALIDATION','reason':f'Cierre {tf} rompió la estructura de continuación del runner','anchor':anchor,'closed_at':last.time+period}
  reversal=all(side*(b.close-b.open)<-f.atr*.20 and (entry_time is None or b.time>=entry_time) for b in (last,previous))
  if rr>=cfg['runner']['reversal_exit_min_r'] and reversal and side*f.trend<.05:return {**out,'exit':True,'state':'MOMENTUM_LOSS','reason':f'Dos cierres {tf} contrarios y pérdida de impulso; proteger recorrido del runner','closed_at':last.time+period}
  return {**out,'state':'ACCEPTABLE_PULLBACK' if side*(last.close-last.open)<0 else 'CONTINUATION'}

class RunnerPerformanceTracker:
 @staticmethod
 def update(row,plan,rr,profit,now):
  row.setdefault('tracking_started_at',now);row['entry_origin']='PENDING' if plan.get('lane')=='PENDING' else 'DIRECT_RUNNER';row['exit_policy']='STRUCTURE_V2'
  row['max_favorable_r']=max(float(row.get('max_favorable_r',0)),rr);row['max_adverse_r']=max(float(row.get('max_adverse_r',0)),-rr);row['last_rr']=rr
  row['max_favorable_usd']=max(float(row.get('max_favorable_usd',0)),profit)
