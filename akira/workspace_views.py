"""Operator shortcuts, live terminal, and source cache controls for Studio."""
import time
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)
from .studio import card


def add_operator_views(w, controller, button):
    audit = w.tabs.widget(11)
    title = w.tabs.tabText(11)
    w.tabs.removeTab(11)
    logs = QTabWidget()
    w.tabs.insertTab(11, logs, title)
    terminal = QWidget()
    layout = QVBoxLayout(terminal)
    intro = QLabel("Sigue las lecturas de MT5, las fuentes consultadas y el motivo de cada decisión de AKIRA.")
    intro.setWordWrap(True)
    layout.addWidget(intro)
    w.activity_text.setMaximumHeight(16777215)
    w.activity_text.setPlaceholderText("Esperando el primer evento de esta sesión.")
    layout.addWidget(w.activity_text, 1)
    layout.addWidget(button("Revisar Bitcoin y oro", w.request_market_review, "Mercado"))
    logs.addTab(terminal,"Terminal en vivo")
    logs.addTab(audit,"Historial de eventos")

    def show_terminal():
        w.navigate("Registros")
        logs.setCurrentIndex(0)

    def switch_risk():
        w.navigate("Ajustes")
        controller.settings.setCurrentIndex(1)

    w.open_terminal=show_terminal
    w.open_risk=switch_risk
    panel=w.home_activity.parentWidget().layout()
    tools=QHBoxLayout()
    panel.removeWidget(w.activity_filter)
    tools.addWidget(w.activity_filter,1)
    tools.addWidget(button("Terminal",show_terminal,"Registros"))
    panel.insertLayout(1,tools)
    actions=w.home_auto.parentWidget().layout()
    actions.insertWidget(actions.count()-1,button("Exportar informe",lambda:w.navigate("Informes"),"Informes"))

    exports=w.tabs.widget(9).layout()
    controller.report_hint=QLabel()
    controller.report_hint.setWordWrap(True)
    exports.insertWidget(1,controller.report_hint)
    logs.currentChanged.connect(lambda index: w.render_logs() if index==1 else None)
    w.tabs.currentChanged.connect(lambda index: w.render_logs() if index==11 else None)
    w.store.event("inicio",{"code":"Sesión iniciada","detail":"La terminal registrará la actividad de esta sesión."})
    w.show_activity({"stage":"START","time":time.time()})
    w.tabs.setCurrentIndex(0)

    maintenance,body=card("Aplicación y caché")
    summary=QLabel();summary.setWordWrap(True);body.addWidget(summary)
    def cache_status():
        state=w.research.snapshot()
        summary.setText(f"{sum(bool(row.get('data')) for row in state.values())} fuentes con datos en memoria. La siguiente consulta vuelve a cargar los precios y noticias disponibles.")
    def clear_cache():
        w.research.clear_cache()
        w.store.event("cache",{"code":"Caché de fuentes vaciada"})
        cache_status()
        w.refresh_research()
    body.addWidget(button("Vaciar caché de fuentes",clear_cache,"Fuentes y liquidez"))
    body.addWidget(w.background)
    body.addWidget(button("Abrir el desinstalador de AKIRA",w.uninstall,"Ajustes"))
    cache_status()
    system=w.tabs.widget(12)
    system.addWidget(maintenance)
    back=button("Volver a Sistema y privacidad",lambda:system.setCurrentIndex(0),"Sistema y privacidad")
    body.addWidget(back)
    for tile in system.widget(0).findChildren(QPushButton):
        if tile.text() in ("Datos y caché","Sistema"):
            tile.clicked.disconnect()
            tile.clicked.connect(lambda checked=False:(cache_status(),system.setCurrentWidget(maintenance)))

    def opened(index):
        if index in (9,10):QTimer.singleShot(0,controller.tick)
    w.tabs.currentChanged.connect(opened)
    w.fin_period.currentTextChanged.connect(lambda _:controller.tick())
    w.fin_symbol.currentTextChanged.connect(lambda _:controller.tick())

