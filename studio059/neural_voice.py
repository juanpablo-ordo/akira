"""Optional Azure neural speech; explicit user opt-in, key held in environment."""
from .credentials import get as credential
import os, re, urllib.request, html, tempfile, winsound
VOICES={"es-ES":"es-ES-ElviraNeural","en-US":"en-US-JennyNeural","zh-CN":"zh-CN-XiaoxiaoNeural"}
class NeuralVoice:
    def speak(self,text,language):
        key=credential("AKIRA_AZURE_SPEECH_KEY","");region=credential("AKIRA_AZURE_SPEECH_REGION","")
        if not key or not re.fullmatch(r"[a-z0-9]+",region):raise RuntimeError("Configura AKIRA_AZURE_SPEECH_KEY y AKIRA_AZURE_SPEECH_REGION")
        voice=VOICES.get(language)
        if not voice:raise ValueError("Idioma no configurado")
        ssml='<speak version="1.0" xml:lang="'+language+'"><voice name="'+voice+'">'+html.escape(text[:4000])+'</voice></speak>'
        req=urllib.request.Request("https://"+region+".tts.speech.microsoft.com/cognitiveservices/v1",data=ssml.encode("utf-8"),headers={
            "Ocp-Apim-Subscription-Key":key,"Content-Type":"application/ssml+xml","X-Microsoft-OutputFormat":"riff-24khz-16bit-mono-pcm","User-Agent":"AKIRA"})
        with urllib.request.urlopen(req,timeout=25) as r:
            data=r.read(20_000_001)
        if len(data)>20_000_000 or data[:4]!=b"RIFF":raise RuntimeError("Audio inválido")
        winsound.PlaySound(data,winsound.SND_MEMORY)
    def stop(self):
        winsound.PlaySound(None,0)

