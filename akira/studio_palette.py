"""Validated appearance settings, independent of Qt and execution."""
import re
from .background_media import valid_name
from .avatar_geometry import SHAPES
ORIGINAL={"bg":"#010b18","panel":"#031326","card":"#031a31","line":"#23ddf4","accent":"#23ddf4","secondary":"#ed58cc","text":"#e3effa","muted":"#88a9bf","green":"#44e5b5","red":"#ff6d89","gold":"#ffc45a"}
PRESETS={
 "AKIRA Original":{},
 "Nebulosa":{"bg":"#100d25","panel":"#1c1635","card":"#231c44","line":"#8c73d8"},
 "Océano":{"bg":"#031722","panel":"#072936","card":"#0b3445","line":"#20cce0"},
 "Aurora":{"bg":"#031b22","panel":"#082f39","card":"#103944","accent":"#44e5b5"},
 "Violeta":{"bg":"#120c27","panel":"#21153f","card":"#2d1c50","line":"#ae84ff","accent":"#b69bff"},
 "Cobre":{"bg":"#1d120d","panel":"#2e2117","card":"#412c1f","line":"#cf925c","accent":"#ffc45a"},
 "Noche polar":{"bg":"#050912","panel":"#0d1729","card":"#14243b","line":"#7098dc"},
 "Carbono":{"bg":"#101315","panel":"#1a2127","card":"#252d34","line":"#658da9"},
 "Claro":{"bg":"#e9f1f7","panel":"#f9fcff","card":"#d9e7f2","line":"#4880a0","text":"#172533","muted":"#3e5f78","accent":"#087b99","secondary":"#a13090","green":"#087b5b","red":"#b52e51"},
}
TEXTURES=("Circuito","Nebulosa","Ondas","Hexagonal","Grafito","Ninguna")
def bounded(v,default,lo,hi):
    try:return max(lo,min(hi,int(v)))
    except (ValueError,TypeError,OverflowError):return default
def normalize(raw):
    raw=raw if isinstance(raw,dict) else {};theme=raw.get("theme","AKIRA Original")
    if theme not in PRESETS:theme={"Azul nocturno":"AKIRA Original","Grafito":"Carbono"}.get(theme,"AKIRA Original") if isinstance(theme,str) else "AKIRA Original"
    avatar=raw.get("avatar_shape","Cerebro")
    if avatar not in SHAPES:avatar="Cerebro"
    colors={}
    for k,v in (raw.get("colors",{}) if isinstance(raw.get("colors"),dict) else {}).items():
        if k in ORIGINAL and isinstance(v,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",v):colors[k]=v.lower()
    texture=raw.get("texture","Circuito");texture=texture if texture in TEXTURES else "Circuito"
    font=raw.get("font","Rajdhani");font=font[:80] if isinstance(font,str) else "Rajdhani"
    media=raw.get("background_file","");media=media if valid_name(media) else ""
    fit=raw.get("background_fit","Rellenar");fit=fit if fit in ("Rellenar","Ajustar") else "Rellenar"
    density=raw.get("density","Estándar");density=density if density in ("Compacto","Estándar","Amplio") else "Estándar"
    return {"avatar_shape":avatar,"background_file":media,"background_enabled":raw.get("background_enabled",False) is True,"background_fit":fit,"background_opacity":bounded(raw.get("background_opacity"),30,0,65),"density":density,"theme":theme,"colors":colors,"texture":texture,"font":font,"font_size":bounded(raw.get("font_size"),16,12,24),"glow":bounded(raw.get("glow"),65,0,100),"motion":bounded(raw.get("motion"),80,0,100),"speed":bounded(raw.get("speed"),100,50,180),"autonomous":raw.get("autonomous",True) is True,"learn":raw.get("learn",True) is True,"animated_background":raw.get("animated_background",False) is True}
def palette(raw):
    v=normalize(raw);return {**ORIGINAL,**PRESETS[v["theme"]],**v["colors"]}

