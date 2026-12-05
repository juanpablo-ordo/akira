import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QCheckBox, QDoubleSpinBox, QComboBox, QFormLayout
from dataclasses import replace
from akira import VERSION
from akira.core import Core, SYMBOLS, FRAMES

def main():
    app=QApplication(sys.argv)
    core=Core()
    window=QWidget(); window.setWindowTitle("AKIRA "+VERSION+" — ingeniería / simulación")
    window.resize(760,460)
    root=QVBoxLayout(window)
    root.addWidget(QLabel("AKIRA 0.5.2 | RECONSTRUCCIÓN LIMPIA"))
    root.addWidget(QLabel("SIMULACIÓN · Sin conexión operativa ni envío de dinero real"))
    status=QLabel(); root.addWidget(status)
    def refresh():
        s=core.snapshot()
        status.setText("Riesgo reservado: %.2f USD | Límite global: %.2f USD | Pausa: %s"%(s["reserved"],s["global_limit"],s["paused"]))
    for symbol in SYMBOLS:
        form=QFormLayout(); root.addLayout(form)
        enabled=QCheckBox(symbol); enabled.setChecked(True); form.addRow(enabled)
        risk=QDoubleSpinBox(); risk.setRange(0.01,1000000); risk.setValue(2); risk.setSuffix(" USD")
        rr=QDoubleSpinBox(); rr.setRange(1,10); rr.setValue(1.8)
        tf=QComboBox(); tf.addItems(list(FRAMES)); tf.setCurrentText("M30")
        form.addRow("Riesgo por orden",risk); form.addRow("R:R mínimo",rr); form.addRow("Marco",tf)
        button=QPushButton("Aplicar "+symbol); form.addRow(button)
        def apply(checked=False,s=symbol,e=enabled,r=risk,q=rr,t=tf):
            p,rev=core.profile(s)
            try:
                core.apply(s,replace(p,enabled=e.isChecked(),risk_usd=r.value(),min_rr=q.value(),frame=t.currentText()),rev)
                refresh()
            except ValueError as exc:
                status.setText(str(exc))
        button.clicked.connect(apply)
    pause=QCheckBox("Pausar nuevas propuestas"); root.addWidget(pause)
    pause.toggled.connect(lambda value:(core.pause(value),refresh()))
    refresh()
    window.setStyleSheet("QWidget { background:#101c2d;color:#e0f4ff;font-size:14px; } QPushButton {background:#16435d;padding:8px;} QDoubleSpinBox,QComboBox {background:#172a41;}")
    if "--self-check" in sys.argv:
        assert window.windowTitle().startswith("AKIRA 0.5.2")
        assert core.snapshot()["global_limit"]==4
        return 0
    window.show()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
