"""Source UI checks before packaging; no model, network or live broker."""
import argparse,json,os,tempfile,traceback
from pathlib import Path

def run(report):
    from tk_runtime import create_root
    from native_ui_check import run_ui_check
    rows=[];original=Path.cwd()
    try:
        for scale in (1.,1.5,2.):
            with tempfile.TemporaryDirectory(prefix='akira-ui-cwd-') as temporary:
                os.chdir(temporary);window=create_root();window.withdraw()
                window.tk.call('tk','scaling',scale)
                row={'scale':scale,'fresh_working_directory':True}
                try:
                    result=run_ui_check(window)
                    row.update(status=result['status'],compact_layout=result['compact_layout'])
                except Exception as error:
                    row.update(status='FAILED',error=str(error),traceback=traceback.format_exc(),
                               diagnostics=getattr(error,'render_diagnostics',{}))
                finally:
                    try:window.destroy()
                    except Exception:pass
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    finally:os.chdir(original)
    result={'status':'PASSED' if all(r['status']=='PASSED' for r in rows) else 'FAILED',
            'live_account_used':False,'model_used':False,'cases':rows}
    Path(report).parent.mkdir(parents=True,exist_ok=True)
    Path(report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',required=True,type=Path);a=p.parse_args()
    raise SystemExit(0 if run(a.report.resolve())['status']=='PASSED' else 1)
