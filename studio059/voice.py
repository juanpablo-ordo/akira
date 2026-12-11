"""Local recognition and Windows speech; optional selected Qt audio endpoints."""
import json, subprocess, tempfile, os,threading
from pathlib import Path

SCRIPT=r"""
param([string]$InputFile,[string]$Mode)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$d=Get-Content -LiteralPath $InputFile -Encoding UTF8 -Raw | ConvertFrom-Json
$oneVoices=@()
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $oneVoices=@([Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]::AllVoices)
} catch {}
if($Mode -eq 'devices'){
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    $voices=if($oneVoices.Count){@($oneVoices | ForEach-Object {@{name=$_.DisplayName;language=$_.Language;backend='WinRT'}})} else {@($s.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {@{name=$_.VoiceInfo.Name;language=$_.VoiceInfo.Culture.Name;backend='System.Speech'}})}
    $recognizers=@([System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | ForEach-Object {@{name=$_.Name;language=$_.Culture.Name}})
    @{voices=@($voices);recognizers=$recognizers} | ConvertTo-Json -Depth 4 -Compress
  } finally {$s.Dispose()}
} elseif($Mode -eq 'speak'){
  if($d.audio_path -and $oneVoices.Count){
    $v=if($d.voice){$oneVoices | Where-Object {$_.DisplayName -eq $d.voice} | Select-Object -First 1} else {$oneVoices | Where-Object {$_.Language -eq $d.language} | Sort-Object Gender -Descending | Select-Object -First 1}
    if(!$v -and !$d.voice){$v=$oneVoices | Where-Object {$_.Language.Split('-')[0] -eq ([string]$d.language).Split('-')[0]} | Sort-Object Gender -Descending | Select-Object -First 1}
    if(!$v){throw 'No hay voz local instalada para el idioma o nombre seleccionado. Elige otra voz o configura Azure.'}
    $s=New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
    try {
      $s.Voice=$v
      $s.Options.SpeakingRate=[Math]::Max(0.5,[Math]::Min(2.0,1.0+([double]$d.rate)*0.04))
      $operation=$s.SynthesizeTextToStreamAsync([string]$d.text)
      $asTask=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetGenericArguments().Length -eq 1 -and $_.GetParameters().Length -eq 1} | Select-Object -First 1
      $task=$asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null,@($operation))
      if(!$task.Wait(30000)){throw 'Tiempo de sintesis local agotado'}
      $stream=$task.Result;$reader=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream);$out=[IO.File]::Create([string]$d.audio_path)
      try {$reader.CopyTo($out)} finally {$out.Dispose();$reader.Dispose();$stream.Dispose()}
    } finally {$s.Dispose()}
    exit 0
  }
  $s=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
    if($d.voice){$s.SelectVoice([string]$d.voice)} elseif($d.language){
      $v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -eq $d.language} | Select-Object -First 1
      if(!$v){$v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq ([string]$d.language).Split('-')[0]} | Select-Object -First 1}
      if(!$v){throw 'No hay voz Windows instalada para el idioma seleccionado'}
      $s.SelectVoice($v.VoiceInfo.Name)
    }
    if($null -ne $d.rate){$s.Rate=[Math]::Max(-10,[Math]::Min(10,[int]$d.rate))}
    if($d.audio_path){
      $fmt=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo -ArgumentList 16000,([System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen),([System.Speech.AudioFormat.AudioChannel]::Mono)
      $s.SetOutputToWaveFile([string]$d.audio_path,$fmt)
    }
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
    if($d.audio_path){$r.SetInputToWaveFile([string]$d.audio_path)} else {$r.SetInputToDefaultAudioDevice()}
    $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $res=$r.Recognize([TimeSpan]::FromSeconds(12))
    if($res){[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Write-Output $res.Text}
  } finally {$r.Dispose()}
}
"""
class Voice:
    def __init__(self):
        self.process=None;self.lock=threading.Lock();self.cancel=threading.Event();self.input_id='';self.output_id='';self.on_level=lambda _:None
    def devices(self):return json.loads(self.run('devices',{}))
    def request_token(self):
        token=threading.Event();self.cancel=token;return token
    def run(self,mode,data,cancel=None):
        if not self.lock.acquire(blocking=False):raise RuntimeError('Audio ocupado; termina la otra solicitud')
        try:
            self.cancel=cancel if cancel is not None else threading.Event()
            if self.cancel.is_set():return ''
            if mode=='listen':
                from . import whisper_local
                if whisper_local.available() or self.input_id:
                    from .local_audio import capture
                    with tempfile.TemporaryDirectory() as folder:
                        path=Path(folder)/'microphone.wav'
                        if not capture(path,self.input_id,self.cancel,self.on_level):return ''
                        if whisper_local.available():return whisper_local.transcribe(path,data.get('language','es-ES'),self.cancel)
                        if self.cancel.is_set():return ''
                        return self._run(mode,{**data,'audio_path':str(path)})
            if mode=='speak' and not data.get('audio_path'):
                from .local_audio import play
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/'speech.wav';self._run(mode,{**data,'audio_path':str(path)})
                    if not self.cancel.is_set():play(path,self.output_id,self.cancel)
                    return ''
            return self._run(mode,data)
        finally:self.lock.release()
    def _run(self,mode,data):
        if os.name!="nt": raise RuntimeError("Voz nativa requiere Windows")
        if self.process is not None and self.process.poll() is None: raise RuntimeError("Audio ocupado")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); script=p/"voice.ps1"; inp=p/"input.json"
            script.write_text(SCRIPT,encoding="utf-8-sig"); inp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            powershell=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
            if not powershell.is_file():raise RuntimeError("PowerShell de Windows no disponible")
            if self.cancel.is_set():return ''
            p=self.process=subprocess.Popen([str(powershell),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),str(inp),mode],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            try:
                out,err=p.communicate(timeout=45)
                if self.cancel.is_set():return ''
                if p.returncode: raise RuntimeError(err.decode("utf-8",errors="replace")[:500] or "Audio interrumpido")
                return out.decode("utf-8",errors="replace").strip()
            except subprocess.TimeoutExpired:
                p.kill();p.communicate();raise RuntimeError("Tiempo de voz agotado")
            finally: self.process=None
    def stop(self):
        self.cancel.set()
        p=self.process
        if p is not None and p.poll() is None:
            try:p.terminate()
            except OSError:pass

