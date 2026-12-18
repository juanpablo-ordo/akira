"""Studio gesture library inside the classic window; no trading or network IO."""
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QMessageBox,QSizePolicy
from PySide6.QtCore import Qt
from studio_widgets import label,button
from studio059.brain_widget import Brain
from studio059.gestures import CONTEXTS,compose,identity


class GestureDialog(QDialog):
    def __init__(self,window):
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.window=window;self.library=window.avatar_motion.library
        self.next_variation=len(self.library.rows)+1
        self.setWindowTitle(window.tr.text('BIBLIOTECA DE GESTOS'));self.resize(580,570)
        layout=QVBoxLayout(self)
        self.preview=Brain(self.library);self.preview.setMinimumHeight(180)
        options=window._visual_studio
        self.preview.set_shape(options.get('avatar_shape','Samoyedo'))
        reduced=options.get('reduce_motion',False)
        self.preview.configure(options.get('avatar_autonomous',True) and not reduced,options.get('avatar_learn',True),
            options.get('avatar_motion',80)/100,options.get('avatar_speed',100)/100,
            options.get('glow',65)/100,options.get('accent','#00ddff'),options.get('secondary','#ff2585'))
        self.preview.set_fps(8 if reduced else options.get('avatar_fps',24));layout.addWidget(self.preview,1)
        self.context=QComboBox()
        for context in CONTEXTS:self.context.addItem(window.tr.text(context),context)
        layout.addWidget(self.context)
        self.context.currentIndexChanged.connect(lambda _:self.preview.set_state(self.context.currentData()))
        self.info=label('','muted');self.info.setWordWrap(True)
        self.info.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Maximum);layout.addWidget(self.info)
        self.saved=QComboBox();layout.addWidget(self.saved)
        row=QHBoxLayout();layout.addLayout(row)
        for title,callback,glyph in (('Actualizar biblioteca',self.refresh,'refresh'),
            ('Reproducir guardado',self.play,'play'),('Crear variación',self.generate,'refresh')):
            row.addWidget(button(window.tr.text(title),callback,glyph=glyph))
        layout.addWidget(button(window.tr.text('Borrar gestos guardados'),self.clear,'danger',glyph='trash'))
        self.refresh()

    def refresh(self):
        selected=self.saved.currentData();self.saved.clear()
        for key,gesture in self.library.rows.items():
            self.saved.addItem(gesture.name.replace(gesture.context,self.window.tr.text(gesture.context),1),key)
        index=self.saved.findData(selected)
        if index>=0:self.saved.setCurrentIndex(index)
        self.info.setText(self.window.tr.text('{count}/{limit} gestos guardados · {reused} reutilizaciones').format(
            count=len(self.library.rows),limit=self.library.LIMIT,reused=self.library.reused)+
            (' · '+self.window.tr.text(self.library.error) if self.library.error else ''))

    def play(self):
        gesture=self.library.rows.get(self.saved.currentData())
        if gesture:
            self.preview.motion.play(gesture);self.preview.state=gesture.context;self.preview.update()

    def generate(self):
        for _ in range(self.library.LIMIT+1):
            gesture=compose(self.context.currentData(),self.next_variation);self.next_variation+=1
            if identity(gesture) not in self.library.rows:
                gesture=self.library.remember(gesture)
                self.refresh();self.saved.setCurrentIndex(self.saved.findData(identity(gesture)));self.play();return

    def clear(self):
        if QMessageBox.question(self,self.window.tr.text('Biblioteca de gestos'),
            self.window.tr.text('¿Eliminar únicamente los gestos guardados?'),
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        old=dict(self.library.rows);old_error=self.library.error;old_reused=self.library.reused
        try:self.library.clear()
        except OSError:
            self.library.rows=old;self.library.error=old_error;self.library.reused=old_reused
            self.info.setText(self.window.tr.text('No se pudo guardar el cambio. La biblioteca se conserva.'));return
        self.preview.motion.active=[];self.preview.motion.manual=False
        self.window.avatar_motion.active=[];self.window.avatar_motion.manual=False;self.refresh()

    def closeEvent(self,event):
        self.preview.timer.stop();super().closeEvent(event)
