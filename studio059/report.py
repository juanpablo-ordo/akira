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

def financial_excel(path,report):
    w=Workbook();s=w.active;s.title="Resumen"
    for k,v in report.items():
        if k not in ("rows","other_cash_flows","by_symbol"):
            s.append([k,json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else str(v)])
    s.column_dimensions["A"].width=26;s.column_dimensions["B"].width=110
    for name,key in (("Deals","rows"),("Otros flujos","other_cash_flows")):
        sheet=w.create_sheet(name);keys=["time","ticket","symbol","position_id","type","entry","volume","profit","commission","swap","fee","net"]
        sheet.append(keys)
        for row in report[key]:
            sheet.append([datetime.fromtimestamp(row[k],timezone.utc).isoformat() if k=="time" else str(row[k]) if k in ("ticket","position_id","symbol") else row[k] for k in keys])
            for c in sheet[sheet.max_row]:
                if isinstance(c.value,str):c.data_type="s"
        sheet.freeze_panes="A2";sheet.auto_filter.ref=sheet.dimensions
        for c in sheet[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="16435D")
    for row in s:
        for c in row:c.data_type="s"
    w.save(path)

