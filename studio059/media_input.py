"""Explicit local image / sampled video inputs; no network decoding."""
import base64,os,subprocess,tempfile
from pathlib import Path
def image_data(path):
    from PySide6.QtGui import QImageReader
    from PySide6.QtCore import QBuffer,QIODevice,QSize
    p=Path(path)
    if not p.is_file() or p.stat().st_size>20*1024**2:raise ValueError("Imagen no disponible o mayor de 20 MiB")
    QImageReader.setAllocationLimit(64)
    reader=QImageReader(str(p));reader.setAutoTransform(True)
    size=reader.size()
    if not size.isValid() or size.width()*size.height()>40_000_000:raise ValueError("Resolución no admitida")
    reader.setScaledSize(size.scaled(QSize(768,768),__import__("PySide6.QtCore",fromlist=["Qt"]).Qt.AspectRatioMode.KeepAspectRatio))
    img=reader.read()
    if img.isNull():raise ValueError("No se pudo decodificar imagen")
    buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not img.save(buf,"JPEG",82):raise ValueError("No se pudo convertir imagen")
    return "data:image/jpeg;base64,"+base64.b64encode(bytes(buf.data())).decode("ascii")
def video_samples(path,ffmpeg):
    p=Path(path).resolve();exe=Path(ffmpeg).resolve()
    if not p.is_file() or p.stat().st_size>512*1024**2 or p.suffix.lower() not in (".mp4",".mov",".mkv",".webm",".avi"):raise ValueError("Video no disponible o mayor de 512 MiB")
    if not exe.is_file() or exe.name.lower() not in ("ffmpeg.exe","ffmpeg"):raise ValueError("Selecciona FFmpeg instalado y confiable")
    # Four samples in the first minute; no audio, no claim of full video understanding.
    with tempfile.TemporaryDirectory() as root:
        frames=[]
        for second in (0,15,30,45):
            out=Path(root)/f"frame{second}.jpg"
            r=subprocess.run([str(exe),"-nostdin","-v","error","-protocol_whitelist","file,pipe","-ss",str(second),"-i",str(p),"-an","-frames:v","1","-vf","scale=768:768:force_original_aspect_ratio=decrease","-y",str(out)],capture_output=True,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if r.returncode==0 and out.is_file():frames.append((second,image_data(out)))
        if not frames:raise ValueError("No se obtuvieron fotogramas")
        return frames

