"""Readable chart labels; prices retain broker decimal precision."""
from math import isfinite

def axis_label(value,mode="Precio",digits=2):
    if type(value) not in (int,float) or not isfinite(value):return "Sin dato"
    if mode=="Precio":
        digits=digits if type(digits) is int and 0<=digits<=10 else 2
        return f"{value:,.{digits}f}"
    if mode=="Volumen":return f"{value:,.0f}"
    return f"{value:,.4f}".rstrip("0").rstrip(".")

