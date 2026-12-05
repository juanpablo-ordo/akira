"""Export diagnostics, not fabricated trades or P/L."""
import json
from datetime import datetime,timezone
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill

def excel(path,events):
    w=Workbook(); s=w.active;s.title="Diagnóstico"
    s.append(["Hora UTC","Evento","Datos"])
    for row in events:
        values=[datetime.fromtimestamp(row["time"],timezone.utc).isoformat(),row["kind"],json.dumps(row["payload"],ensure_ascii=False,default=str)[:32000]]
        # Force all cells to string, not spreadsheet formulas.
        s.append(values)
        for cell in s[s.max_row]: cell.data_type="s"
    for cell in s[1]:
        cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="16435D")
    for k,v in (("A",30),("B",24),("C",100)):s.column_dimensions[k].width=v
    s.freeze_panes="A2";s.auto_filter.ref=s.dimensions;w.save(path)
