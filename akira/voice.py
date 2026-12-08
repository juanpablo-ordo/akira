"""Windows native speech fallback. Not a neural voice or simultaneous streaming."""
import json, subprocess, tempfile, os,threading
from pathlib import Path

SCRIPT=r"""
param([string]$InputFile,[string]$Mode)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$d=Get-Content -LiteralPath $InputFile -Encoding UTF8 -Raw | ConvertFrom-Json
if($Mode -eq 'devices'){
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    $voices=@($s.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {@{name=$_.VoiceInfo.Name;language=$_.VoiceInfo.Culture.Name}})
    $recognizers=@([System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | ForEach-Object {@{name=$_.Name;language=$_.Culture.Name}})
    @{voices=$voices;recognizers=$recognizers} | ConvertTo-Json -Depth 4 -Compress
  } finally {$s.Dispose()}
} elseif($Mode -eq 'speak'){
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    if($d.voice){$s.SelectVoice([string]$d.voice)} elseif($d.language){
      $v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -eq $d.language} | Select-Object -First 1
      if(!$v){$v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq ([string]$d.language).Split('-')[0]} | Select-Object -First 1}
      if($v){$s.SelectVoice($v.VoiceInfo.Name)}
    }
    if($null -ne $d.rate){$s.Rate=[Math]::Max(-10,[Math]::Min(10,[int]$d.rate))}
    $s.Speak([string]$d.text)
  } finally {$s.Dispose()}
} elseif($Mode -eq 'listen'){
  $culture=[System.Globalization.CultureInfo]::GetCultureInfo([string]$d.language)
  $rs=@([System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers())
  $ri=$rs | Where-Object {$_.Culture.Name -eq $culture.Name} | Select-Object -First 1
  if(!$ri){$ri=$rs | Where-Object {$_.Culture.TwoLetterISOLanguageName -eq $culture.TwoLetterISOLanguageName} | Select-Object -First 1}
  if(!$ri){throw 'No hay reconocedor de Windows instalado para este idioma. Instala Speech en Configuración de Windows.'}
  $r=New-Object System.Speech.Recognition.SpeechRecognitionEngine -ArgumentList $ri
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
        self.process=None;self.lock=threading.Lock()
    def devices(self):return json.loads(self.run('devices',{}))
    def run(self,mode,data):
        if not self.lock.acquire(blocking=False):raise RuntimeError('Audio ocupado; termina la otra solicitud')
        try:return self._run(mode,data)
        finally:self.lock.release()
    def _run(self,mode,data):
        if os.name!="nt": raise RuntimeError("Voz nativa requiere Windows")
        if self.process is not None and self.process.poll() is None: raise RuntimeError("Audio ocupado")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); script=p/"voice.ps1"; inp=p/"input.json"
            script.write_text(SCRIPT,encoding="utf-8-sig"); inp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            powershell=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
            if not powershell.is_file():raise RuntimeError("PowerShell de Windows no disponible")
            self.process=subprocess.Popen([str(powershell),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),str(inp),mode],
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
