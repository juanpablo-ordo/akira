"""Small vector navigation icons; no emoji font dependency or remote assets."""
from functools import lru_cache
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QPixmap,QIcon,QPainter,QColor
from PySide6.QtSvg import QSvgRenderer

PATHS={
    "Notificaciones":'<path d="M5 17h14l-2-4V9a5 5 0 0 0-10 0v4Zm5 3a2 2 0 0 0 4 0M12 2v2"/>',
    "Balance":'<path d="M3 6h17v15H3ZM3 6V3h14v3M15 11h6v5h-6Z"/><circle cx="17" cy="13.5" r=".6"/>',
    "Patrimonio":'<path d="m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5"/>',
    "Flotante":'<path d="m2 20 6-10 5 5L22 3m-6 0h6v6"/>',
    "P/L del día":'<rect x="3" y="5" width="18" height="17" rx="2"/><path d="M7 2v6M17 2v6M3 11h18M7 15h3M14 15h3M7 18h3"/>',
    "Riesgo reservado / límite":'<path d="m12 2 9 4v6c0 5-5 9-9 10-4-1-9-5-9-10V6ZM12 6v12M9 15l3 3 3-3"/>',
    "Ciclo de análisis":'<path d="M20 7A9 9 0 0 0 4 5L2 9m0-6v6h6M4 17a9 9 0 0 0 16 2l2-4m0 6v-6h-6"/>',
    "BTCUSDm":'<circle cx="12" cy="12" r="10" fill="#f7931a" stroke="#f7931a"/><path d="M9 5v14m3-14v14M7 7h7c5 0 5 5 0 5H8m6 0c6 0 6 5 0 5H7" stroke="#ffffff"/>',
    "XAUUSDm":'<path d="m8 3-2 6h12l-2-6ZM3 13l-2 7h10l-2-7Zm12 0-2 7h10l-2-7Z" fill="#ffd34f" stroke="#ffd34f"/>',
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

ALIASES={'Estado de conexión':'Fuentes y liquidez','Servidor MT5':'Cuenta MT5','Cuenta detectada':'Cuenta MT5','Última lectura':'Ciclo de análisis','Fuentes actualizadas':'Fuentes y liquidez','Instrumento':'Mercado','Calidad de datos':'Sistema y privacidad','Liquidaciones Bybit':'Fuentes y liquidez','Ejecuciones':'Operaciones','Resultado neto':'Patrimonio','Neto realizado':'Patrimonio','Comisiones':'Balance','Descenso realizado':'Rendimiento'}


@lru_cache(maxsize=96)
def icon(label,color):
    color=QColor(color).name()
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g fill="none" stroke="'+color+'" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+PATHS.get(ALIASES.get(label,label),PATHS["Ajustes"])+'</g></svg>'
    renderer=QSvgRenderer(QByteArray(svg.encode('utf-8')))
    pixmap=QPixmap(48,48);pixmap.fill(QColor(0,0,0,0));painter=QPainter(pixmap);renderer.render(painter);painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
