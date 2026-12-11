"""Independent horizon analysis; a shared gateway still limits exposure."""
from dataclasses import replace
from .core import FRAMES
from .decision import ranked
def data_for(data,frame):
    if frame==data.get("frame"):return data
    h=data.get("histories",{})
    return {**data,"frame":frame,"bars":h.get(frame,[]),"higher":{f:v for f,v in h.items() if f in FRAMES and FRAMES[f]>FRAMES[frame]}}
def multi_ranked(symbol,profile,rev,data,now):
    choices=[];diagnostics={}
    for f in (profile.frame,*profile.extra_frames):
        try:
            rows,diag=ranked(symbol,replace(profile,frame=f),rev,data_for(data,f),now)
            choices.extend(replace(x,proposal=replace(x.proposal,frame=f)) for x in rows);diagnostics[f]=diag
        except (ValueError,KeyError,TypeError) as e:diagnostics[f]={"code":"FRAME_ERROR","detail":str(e)[:160]}
    return sorted(choices,key=lambda c:c.score,reverse=True),diagnostics

