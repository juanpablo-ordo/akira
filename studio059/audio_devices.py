"""Named Qt audio endpoints with stable IDs; no implicit microphone capture."""
from PySide6.QtWidgets import QComboBox
from PySide6.QtMultimedia import QMediaDevices


class DevicePicker(QComboBox):
    def __init__(self,kind,selected="",parent=None):
        super().__init__(parent);self.kind=kind;self.refresh(selected)
    def refresh(self,selected=None):
        selected=self.text() if selected is None else selected
        self.blockSignals(True);self.clear()
        default=QMediaDevices.defaultAudioInput() if self.kind=="input" else QMediaDevices.defaultAudioOutput()
        self.addItem(("Predeterminado · "+default.description()) if not default.isNull() else
                     ("Sin micrófono detectado" if self.kind=="input" else "Sin altavoz detectado"),"")
        devices=QMediaDevices.audioInputs() if self.kind=="input" else QMediaDevices.audioOutputs()
        for device in devices:self.addItem(device.description(),bytes(device.id()).decode('utf-8',errors='replace'))
        index=self.findData(selected)
        if selected and index<0:self.addItem("Dispositivo desconectado",selected);index=self.count()-1
        self.setCurrentIndex(max(0,index));self.blockSignals(False)
    def text(self):return self.currentData() or ""
    def setPlaceholderText(self,text):self.setToolTip(text)
    def device(self):
        selected=self.text()
        if not selected:
            current=QMediaDevices.defaultAudioInput() if self.kind=="input" else QMediaDevices.defaultAudioOutput()
            if current.isNull():
                raise RuntimeError("Windows no detectó "+("un micrófono" if self.kind=="input" else "un altavoz"))
            return current
        devices=QMediaDevices.audioInputs() if self.kind=="input" else QMediaDevices.audioOutputs()
        for device in devices:
            if bytes(device.id()).decode('utf-8',errors='replace')==selected:return device
        raise RuntimeError("El dispositivo seleccionado está desconectado")
