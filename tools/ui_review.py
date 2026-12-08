"""Opt-in review images from the isolated CI self-check, with no live account."""
import base64
from pathlib import Path
from PySide6.QtCore import QByteArray,QBuffer,QIODevice,Qt
from PySide6.QtGui import QImage


def main():
    for name in ('inicio-1440.png','02.png','03.png','04.png','06.png','07.png','08.png','09.png','10.png','11.png','13.png','14.png'):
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
