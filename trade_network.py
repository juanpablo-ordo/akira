"""Local supervised trading model. Training runs on the evolution worker only."""
import hashlib
import json
import math

KIND = 'mlp_10_8_1_v1'


def fit_network(rows):
    import numpy as np
    # Fit scaling on training data alone. Deterministic full-batch Adam.
    x = np.asarray([r['features'] for r in rows],dtype=np.float64)
    y = np.asarray([r['net']>0 for r in rows],dtype=np.float64)
    mu = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0),.05)
    x = np.clip((x-mu)/scale,-4,4)
    rng = np.random.default_rng(103)
    params = [rng.normal(0,.3,(10,8)),np.zeros(8),rng.normal(0,.3,8),np.zeros(1)]
    first = [np.zeros_like(p) for p in params]
    second = [np.zeros_like(p) for p in params]
    for step in range(1,101):
        w,b,v,c = params
        hidden = np.tanh(x@w+b)
        pred = 1/(1+np.exp(-np.clip(hidden@v+c,-25,25)))
        error = (pred-y)/len(y)
        delta = error[:,None]*v*(1-hidden**2)
        gradients = (x.T@delta+.008*w,delta.sum(axis=0),hidden.T@error+.008*v,error.sum())
        for p,m,s,g in zip(params,first,second,gradients):
            m *= .9
            m += .1*g
            s *= .999
            s += .001*g*g
            p -= .025*(m/(1-.9**step))/(np.sqrt(s/(1-.999**step))+1e-8)
    return {'kind':KIND,'mean':mu.tolist(),'scale':scale.tolist(),
            'hidden':w.T.tolist(),'bias':b.tolist(),'out':v.tolist(),'offset':float(c[0])}


def probability(weights, features):
    if isinstance(weights,list):  # previous validated linear model
        if len(weights)!=11 or len(features)!=10:
            raise ValueError('Dimensiones de modelo inválidas')
        z = weights[0]+sum(w*x for w,x in zip(weights[1:],features))
    else:
        if weights['kind']!=KIND or len(features)!=10:
            raise ValueError('Versión de red inválida')
        x = [max(-4,min(4,(f-m)/s)) for f,m,s in zip(features,weights['mean'],weights['scale'],strict=True)]
        z = weights['offset']
        for w,b,v in zip(weights['hidden'],weights['bias'],weights['out'],strict=True):
            z += v*math.tanh(b+sum(a*d for a,d in zip(w,x,strict=True)))
    if not math.isfinite(z):
        raise ValueError('Predicción no finita')
    return 1/(1+math.exp(-max(-25,min(25,z))))


def fingerprint(model):
    fields = [model[k] for k in ('weights','base_rate','feature_version','evaluation_end')]
    return hashlib.sha256(json.dumps(fields,sort_keys=True,allow_nan=False).encode()).hexdigest()


def intact(model):
    try:
        if not model or not model.get('promoted'):
            return False
        if isinstance(model['weights'],list) and 'model_id' not in model:
            return len(model['weights'])==11 and all(math.isfinite(v) for v in model['weights'])
        return fingerprint(model)==model['model_id']
    except (TypeError,ValueError,KeyError,AttributeError):
        return False


def monitor(model, previous, rows, evaluate):
    """Use a new, fully post-deployment batch for drift and rollback."""
    if not intact(model):
        return (previous if intact(previous) else None),'Pesos dañados. Se retiró el modelo activo.'
    threshold = max(model['evaluation_end'],model.get('monitored_through',0))
    unseen = [r for r in rows if r['opened_at']>threshold]
    if len(unseen)<20:
        return model,''
    metrics = evaluate(model['weights'],unseen,model['base_rate'])
    end = unseen[-1]['closed_at']
    model.update(monitored_through=end,monitor_metrics=metrics)
    if metrics['brier'] <= metrics['baseline_brier']+.02 and not (
            metrics['selected']>=10 and metrics['selected_net']<=0):
        return model,''
    if intact(previous):
        old = evaluate(previous['weights'],unseen,previous['base_rate'])
        if (old['brier']<min(metrics['brier'],old['baseline_brier']) and
                old['selected']>=10 and old['selected_net']>0 and old['selected_mean']>old['baseline_mean']):
            previous.update(monitored_through=end,monitor_metrics=old)
            return previous,'Deterioro en cierres nuevos. Se restauró el modelo anterior.'
    return None,'Deterioro en cierres nuevos. Se retiró el ajuste aprendido.'
