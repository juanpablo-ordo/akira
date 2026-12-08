"""Small vector navigation icons; no emoji font dependency or remote assets."""
from functools import lru_cache
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QPixmap,QIcon,QPainter,QColor
from PySide6.QtSvg import QSvgRenderer

PATHS={
    "Enviar":'<path d="m2 3 20 9-20 9 4-9ZM6 12h16"/>',
    "Adjuntar":'<path d="m8 13 7-7a3 3 0 0 1 4 4L9 20a5 5 0 0 1-7-7L13 2"/>',
    "Cerrar":'<path d="m5 5 14 14M5 19 19 5"/>',
    "Reproducir":'<path d="m7 3 14 9-14 9Z"/>',
    "Detener":'<rect x="5" y="5" width="14" height="14" rx="1"/>',
    "Llamar":'<path d="M4 3h4l2 5-3 2c2 4 3 5 7 7l2-3 5 2v4c-8 3-20-9-17-17Z"/>',
    "Inicio":'<path d="M3 11 12 3l9 8M5 10v11h5v-7h4v7h5V10"/>',
    "Mercado":'<path d="M4 21V12m5 9V4m5 17V9m5 12V2"/>',
    "Operaciones":'<path d="m3 17 6-7 5 4 7-10m-6 0h6v6"/>',
    "Cuenta MT5":'<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v7c0 4 18 4 18 0V5M3 12v7c0 4 18 4 18 0v-7"/>',
    "Fuentes y liquidez":'<path d="M2 8c6-6 14-6 20 0M5 12c4-4 10-4 14 0M9 16c2-2 4-2 6 0"/><circle cx="12" cy="20" r="1"/>',
    "Investigación":'<path d="M12 5v16M3 4c3-1 6-1 9 1 3-2 6-2 9-1v15c-3-1-6-1-9 2-3-3-6-3-9-2Z"/>',
    "Chat":'<path d="M3 4h18v13H9l-6 5Z"/><path d="M7 8h10M7 12h7"/>',
    "IA y voz":'<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8"/>',
    "Ajustes":'<path d="M4 5h16M4 12h16M4 19h16"/><circle cx="8" cy="5" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="19" r="2"/>',
    "Informes":'<path d="M5 2h10l5 5v15H5ZM15 2v6h5M8 12h9M8 16h9M8 19h6"/>',
    "Rendimiento":'<path d="M3 3v18h19M6 16l4-6 4 2 6-8m-5 0h5v5"/>',
    "Registros":'<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 7h8M8 12h8M8 17h8"/>',
    "Sistema y privacidad":'<path d="m12 2 9 4v6c0 5-5 9-9 10-4-1-9-5-9-10V6ZM8 12l3 3 5-6"/>',
    "Apariencia":'<circle cx="12" cy="12" r="9"/><path d="m8 16 3-8 6-1-3 7ZM11 8l3 6"/>',
}


@lru_cache(maxsize=96)
def icon(label,color):
    color=QColor(color).name()
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g fill="none" stroke="'+color+'" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+PATHS.get(label,PATHS["Ajustes"])+'</g></svg>'
    renderer=QSvgRenderer(QByteArray(svg.encode('utf-8')))
    pixmap=QPixmap(48,48);pixmap.fill(QColor(0,0,0,0));painter=QPainter(pixmap);renderer.render(painter);painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
