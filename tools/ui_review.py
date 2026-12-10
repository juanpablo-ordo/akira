"""Opt-in review images from the isolated CI self-check, with no live account."""
import base64
from pathlib import Path
from PySide6.QtCore import QByteArray,QBuffer,QIODevice,Qt
from PySide6.QtGui import QImage


def main():
    for name in ('fixture-inicio.png','fixture-mercado.png','fixture-informes.png','09.png','14.png'):
        image=QImage(str(Path('ui-validation')/name))
        if image.isNull():raise RuntimeError('Missing source UI capture: '+name)
        image=image.scaled(1200,800,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        data=QByteArray();stream=QBuffer(data);stream.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(stream,'PNG'):raise RuntimeError('Preview serialization failed')
        stream.close();encoded=base64.b64encode(bytes(data)).decode('ascii')
        print('AKIRA_PREVIEW_START:'+name,flush=True)
        for offset in range(0,len(encoded),4000):print('AKIRA_PREVIEW_DATA:'+encoded[offset:offset+4000],flush=True)
        print('AKIRA_PREVIEW_END:'+name,flush=True)


if __name__=='__main__':main()
