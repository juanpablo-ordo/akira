"""Responsive sizing shared by Studio widgets; no Qt dependency."""


def columns_for_width(width,min_cell=170,max_columns=6,gap=8):
    if min_cell<=0 or max_columns<1 or gap<0:raise ValueError("Medidas de layout inválidas")
    return max(1,min(max_columns,int((max(0,width)+gap)//(min_cell+gap))))
