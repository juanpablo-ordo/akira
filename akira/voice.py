"""Windows native speech fallback. Not a neural voice or simultaneous streaming."""
import json, subprocess, tempfile, os
from pathlib import Path

SCRIPT=r"""
param([string]$InputFile,[string]$Mode)
Add-Type -AssemblyName System.Speech
$d=Get-Content -LiteralPath $InputFile -Encoding UTF8 -Raw | ConvertFrom-Json
if($Mode -eq 'speak'){
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    if($d.voice){$s.SelectVoice([string]$d.voice)}
    $s.Speak([string]$d.text)
  } finally {$s.Dispose()}
} elseif($Mode -eq 'listen'){
  $culture=[System.Globalization.CultureInfo]::GetCultureInfo([string]$d.language)
  $r=New-Object System.Speech.Recognition.SpeechRecognitionEngine($culture)
  try {
    $r.SetInputToDefaultAudioDevice()
    $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $res=$r.Recognize([TimeSpan]::FromSeconds(12))
    if($res){[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Write-Output $res.Text}
  } finally {$r.Dispose()}
}
"""
class Voice:
    def __init__(self):
        self.process=None
    def run(self,mode,data):
        if os.name!="nt": raise RuntimeError("Voz nativa requiere Windows")
        if self.process is not None and self.process.poll() is None: raise RuntimeError("Audio ocupado")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); script=p/"voice.ps1"; inp=p/"input.json"
            script.write_text(SCRIPT,encoding="utf-8-sig"); inp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            self.process=subprocess.Popen(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),str(inp),mode],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            try:
                out,err=self.process.communicate(timeout=45)
                if self.process.returncode: raise RuntimeError(err.decode("utf-8",errors="replace")[:500] or "Audio interrumpido")
                return out.decode("utf-8",errors="replace").strip()
            except subprocess.TimeoutExpired:
                self.process.kill(); self.process.communicate(); raise RuntimeError("Tiempo de voz agotado")
            finally: self.process=None
    def stop(self):
        p=self.process
        if p is not None and p.poll() is None: p.terminate()
