"""Source UI checks before packaging; no model, network or live broker."""
import argparse,json,os,shutil,subprocess,tempfile,traceback
from pathlib import Path

def run(report):
    from tk_runtime import create_root
    from native_ui_check import run_ui_check
    rows=[];original=Path.cwd()
    try:
        for scale in (1.,1.5,2.):
            with tempfile.TemporaryDirectory(prefix='akira-ui-cwd-') as temporary:
                os.chdir(temporary);window=None
                row={'scale':scale,'fresh_working_directory':True}
                try:
                    window=create_root();window.withdraw()
                    window.tk.call('tk','scaling',scale)
                    result=run_ui_check(window)
                    row.update(status=result['status'],compact_layout=result['compact_layout'])
                except Exception as error:
                    row.update(status='FAILED',error=str(error),traceback=traceback.format_exc(),
                               diagnostics=getattr(error,'render_diagnostics',{}))
                finally:
                    try:window.destroy()
                    except Exception:pass
                    os.chdir(original)
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    finally:os.chdir(original)
    result={'status':'PASSED' if all(r['status']=='PASSED' for r in rows) else 'FAILED',
            'live_account_used':False,'model_used':False,'cases':rows}
    Path(report).parent.mkdir(parents=True,exist_ok=True)
    Path(report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result

def run_frozen(executable,report):
    from frozen_ui_contract import require_render_check
    from native_studio_check import require_studio_check
    executable=Path(executable).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='akira-ui-installed-') as temporary:
        root=Path(temporary);installed=root/'application'
        shutil.copytree(executable.parent,installed)
        for index in range(3):
            output=Path(report).parent/('INSTALLED_UI_'+str(index)+'.json')
            output.parent.mkdir(parents=True,exist_ok=True)
            command=[str(installed/executable.name),'--self-check',str(output),'--app-root',str(root/('userdata-'+str(index)))]
            proc=subprocess.run(command,timeout=120,capture_output=True,text=True,encoding='utf-8',errors='replace')
            data=json.loads(output.read_text(encoding='utf-8')) if output.is_file() else {}
            row={'iteration':index,'status':'FAILED','error':data.get('error') or proc.stderr[-500:]}
            try:
                if proc.returncode or data.get('status')!='PASSED':raise RuntimeError(row['error'])
                require_render_check(data);require_studio_check(data)
                row.update(status='PASSED',error='',compact_layout=data['render_check']['compact_layout'])
            except Exception as error:row['error']=str(error)
            rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    result={'status':'PASSED' if all(r['status']=='PASSED' for r in rows) else 'FAILED',
            'live_account_used':False,'model_used':False,'cases':rows}
    Path(report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',required=True,type=Path)
    p.add_argument('--frozen-exe',type=Path);a=p.parse_args()
    result=run_frozen(a.frozen_exe,a.report.resolve()) if a.frozen_exe else run(a.report.resolve())
    raise SystemExit(0 if result['status']=='PASSED' else 1)
