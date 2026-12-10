"""Causal features and small regularized logistic model; not an LLM weight update.
Only chronologically disjoint training, calibration and evaluation samples qualify.
"""
from math import exp,log,sqrt,isfinite
from statistics import mean,median
FEATURES=("rr","strength","efficiency","atr_ratio","spread_ratio","side","kind_limit","kind_stop")
def regime(bars,atr):
    seq=bars[-41:];changes=[abs(b.c-a.c) for a,b in zip(seq,seq[1:])]
    total=sum(changes);eff=abs(seq[-1].c-seq[0].c)/total if total else 0.
    prior=[max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(seq[:-1],seq[1:])][:-1]
    ratio=atr/max(median(prior),atr*.1) if prior and atr>0 else 1.
    return {"efficiency":eff,"atr_ratio":ratio,"volatility":"shock" if ratio>=2.5 else "high" if ratio>=1.6 else "normal"}
def features(p,quality):
    local=quality.get("local",{});atr=local.get("atr14",0)
    try:
        v=[float(quality["rr_after_spread"]),float(local["trend_strength_atr"]),float(local["efficiency"]),float(local["atr_ratio"]),float(quality["spread"])/atr,float(p.side),float(p.kind=="LIMIT"),float(p.kind=="STOP")]
    except (KeyError,ValueError,TypeError,ZeroDivisionError):return None
    return v if all(isfinite(x) for x in v) else None
def sigmoid(z):return 1/(1+exp(-max(-35,min(35,z))))
def predict(model,x):
    if not model or model.get("status")!="VALIDATED" or not x or len(x)!=len(FEATURES):return None
    z=[max(-6,min(6,(v-m)/s)) for v,m,s in zip(x,model["mean"],model["scale"])]
    raw=model["bias"]+sum(a*b for a,b in zip(model["weights"],z))
    return sigmoid(model["cal_bias"]+model["cal_slope"]*raw)
def fit_logistic(xs,ys,epochs=250,reg=.08):
    d=len(xs[0]);w=[0.]*d;b=0.
    for _ in range(epochs):
        errors=[sigmoid(b+sum(a*v for a,v in zip(w,x)))-y for x,y in zip(xs,ys)]
        b-=.12*mean(errors)
        w=[v-.12*(mean(e*x[i] for e,x in zip(errors,xs))+reg*v) for i,v in enumerate(w)]
    return b,w
def train(rows):
    sample=[r for r in rows if isinstance(r.get("opened_at"),(int,float)) and isinstance(r.get("closed_at"),(int,float)) and r["opened_at"]<=r["closed_at"] and isinstance(r.get("features"),list) and len(r["features"])==len(FEATURES) and all(isfinite(x) for x in r["features"])]
    sample.sort(key=lambda r:r["closed_at"])
    n=len(sample)
    if n<180:return {"status":"INSUFFICIENT_SAMPLE","n":n,"required":180}
    a,b=int(n*.6),int(n*.8);tr,cal,test=sample[:a],sample[a:b],sample[b:]
    # Purge any training observation that had not closed before the next block's entries.
    tr=[r for r in tr if r["closed_at"]<min(x["opened_at"] for x in cal)]
    cal=[r for r in cal if r["closed_at"]<min(x["opened_at"] for x in test)]
    if len(tr)<90 or min(len(cal),len(test))<30:return {"status":"INSUFFICIENT_PURGED_SAMPLE","n":n}
    labels=lambda rs:[int(r["net_r"]>0) for r in rs]
    if any(len(set(labels(rs)))<2 for rs in (tr,cal,test)):return {"status":"INSUFFICIENT_CLASSES","n":n}
    centers=[mean(r["features"][i] for r in tr) for i in range(len(FEATURES))]
    scales=[max(.001,sqrt(mean((r["features"][i]-centers[i])**2 for r in tr))) for i in range(len(FEATURES))]
    def norm(r):return [max(-6,min(6,(v-m)/s)) for v,m,s in zip(r["features"],centers,scales)]
    bias,w=fit_logistic([norm(r) for r in tr],labels(tr))
    def raw(r):return bias+sum(a*v for a,v in zip(w,norm(r)))
    cb,cw=fit_logistic([[raw(r)] for r in cal],labels(cal),reg=.03)
    model={"status":"VALIDATED","n":n,"mean":centers,"scale":scales,"bias":bias,"weights":w,"cal_bias":cb,"cal_slope":cw[0]}
    probs=[predict(model,r["features"]) for r in test];ys=labels(test);baseline=mean(labels(tr))
    brier=mean((p-y)**2 for p,y in zip(probs,ys));base=mean((baseline-y)**2 for y in ys)
    bins=[]
    for i in range(5):
        pairs=[(p,y) for p,y in zip(probs,ys) if min(4,int(p*5))==i]
        if pairs:bins.append({"n":len(pairs),"predicted":mean(p for p,y in pairs),"observed":mean(y for p,y in pairs)})
    ece=sum(x["n"]*abs(x["predicted"]-x["observed"]) for x in bins)/len(test)
    model.update({"train_n":len(tr),"calibration_n":len(cal),"test_n":len(test),"brier":brier,"baseline_brier":base,"ece":ece,"bins":bins})
    if brier>=base or ece>.15 or cw[0]<=0:model["status"]="NOT_VALIDATED"
    return model
def context_for(report,symbol,frame,p,quality):
    model=(report or {}).get("predictors",{}).get(symbol+"|"+frame,{})
    x=features(p,quality);prob=predict(model,x)
    return {"status":model.get("status","NO_SAMPLE"),"n":model.get("n",0),"estimated_positive_net_probability":prob,"brier":model.get("brier"),"baseline_brier":model.get("baseline_brier"),"note":"Out-of-sample research estimate; not a guarantee or a live causal proof"}
def adaptive_score(c,report,symbol,frame,enabled):
    if not enabled:return c.score
    q=context_for(report,symbol,frame,c.proposal,c.evidence)
    p=q["estimated_positive_net_probability"]
    # Only bounded ordering within already qualified candidates. No geometry or size changes.
    observed=0.
    for g in (report or {}).get("groups",[]):
        if tuple(g["group"][:3])!=(symbol,frame,c.proposal.kind) or not g.get("sample_sufficient"):continue
        # Use a lower-bound performance adjustment only when both chronological slices agree.
        tr=g["train"].get("mean_interval_approx");te=g["holdout"].get("mean_interval_approx")
        if tr and te and min(tr[0],te[0])>0:observed=max(observed,min(3.,min(tr[0],te[0])*3))
        elif tr and te and max(tr[1],te[1])<0:observed=min(observed,-min(3.,-max(tr[1],te[1])*3))
    return c.score+observed+(0 if p is None else max(-5,min(5,(p-.5)*10)))

def adaptive_order(choices,report,symbol,frame,enabled):
    return sorted(choices,key=lambda c:adaptive_score(c,report,symbol,frame,enabled),reverse=True) if enabled else choices
def risk_factor(profile,quality):
    if not profile.volatility_guard:return 1.
    ratio=quality.get("local",{}).get("atr_ratio")
    if not isinstance(ratio,(float,int)) or not isfinite(ratio):return .5
    return max(.35,min(1.,1/max(1.,ratio)))

