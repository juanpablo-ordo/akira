"""Studio shell, installed textures, appearance controls and read-only dashboard cards."""
from pathlib import Path
import time,math
from PySide6.QtCore import Qt,QTimer,QRectF,QUrl,QSize
from PySide6.QtGui import QColor,QPainter,QPixmap,QFont,QLinearGradient,QFontDatabase,QIcon,QImageReader,QMovie
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QButtonGroup,QComboBox,QCheckBox,QSpinBox,QColorDialog,QFontComboBox,QFormLayout,QPlainTextEdit,QScrollArea,QMessageBox,QInputDialog,QSizePolicy,QGridLayout,QStyle,QLineEdit,QDoubleSpinBox,QTabWidget,QFileDialog)
from .studio_palette import PRESETS,TEXTURES,normalize,palette,ORIGINAL
from .gestures import CONTEXTS
from .avatar_geometry import SHAPES
from .studio_icons import icon as navigation_icon
from .background_media import import_media,resolve_media
ASSETS=Path(__file__).resolve().parent/'assets'
def install_brand(app):
    for name in ('Rajdhani-Regular.ttf','Rajdhani-SemiBold.ttf'):
        p=ASSETS/'fonts'/name
        if p.is_file():QFontDatabase.addApplicationFont(str(p))
    app.setFont(QFont('Rajdhani' if 'Rajdhani' in QFontDatabase.families() else 'Segoe UI',12))
    icon=QIcon(str(ASSETS/'akira.ico'));app.setWindowIcon(icon);return icon
class Surface(QWidget):
    def __init__(self):
        super().__init__();self.pref=normalize({});self.tile=None;self.phase=0;self.timer=QTimer(self);self.timer.setInterval(80);self.timer.timeout.connect(self.advance);self.media_root=None;self.media_key=None;self.media=None;self.movie=None;self.player=None;self.sink=None;self.media_error=""
    def set_media_root(self,root):self.media_root=Path(root)
    def stop_media(self):
        if self.movie:self.movie.stop();self.movie.deleteLater();self.movie=None
        if self.player:self.player.stop();self.player.deleteLater();self.player=None
        if self.sink:self.sink.deleteLater();self.sink=None
        self.media=None
    def media_failed(self,message):self.media_error=str(message)[:200];self.update()
    def start_media(self):
        key=(self.pref["background_enabled"],self.pref["background_file"])
        if key==self.media_key:return
        self.stop_media();self.media_key=key;self.media_error=""
        if not key[0] or not key[1] or self.media_root is None:return
        path=resolve_media(self.media_root,key[1])
        if not path:self.media_failed("Fondo local no disponible");return
        try:
            ext=path.suffix.lower()
            if ext==".gif":
                reader=QImageReader(str(path));size=reader.size()
                if not size.isValid() or size.width()*size.height()>8_000_000:raise ValueError("GIF demasiado grande o inválido")
                self.movie=QMovie(str(path));self.movie.setCacheMode(QMovie.CacheMode.CacheNone);self.movie.setScaledSize(size.scaled(1280,720,Qt.AspectRatioMode.KeepAspectRatio));self.movie.frameChanged.connect(self.update_movie)
                if not self.movie.isValid():raise ValueError("GIF no compatible")
                if self.isVisible():self.movie.start()
            elif ext in (".mp4",".mov",".webm",".mkv"):
                from PySide6.QtMultimedia import QMediaPlayer,QVideoSink
                self.player=QMediaPlayer(self);self.sink=QVideoSink(self);self.player.setVideoSink(self.sink);self.sink.videoFrameChanged.connect(self.video_frame);self.player.errorOccurred.connect(lambda error,msg:self.media_failed(msg));self.player.setLoops(-1);self.player.setSource(QUrl.fromLocalFile(str(path)))
                if self.isVisible():self.player.play()
            else:
                reader=QImageReader(str(path));reader.setAutoTransform(True);size=reader.size()
                if not size.isValid() or size.width()*size.height()>30_000_000:raise ValueError("Imagen inválida o demasiado grande")
                reader.setScaledSize(size.scaled(1920,1080,Qt.AspectRatioMode.KeepAspectRatio));img=reader.read()
                if img.isNull():raise ValueError("No se pudo leer la imagen")
                self.media=QPixmap.fromImage(img)
        except Exception as exc:self.stop_media();self.media_failed(exc)
    def update_movie(self,*args):
        if self.movie:self.media=self.movie.currentPixmap();self.update()
    def video_frame(self,frame):
        if not self.isVisible() or not frame.isValid():return
        img=frame.toImage()
        if not img.isNull():self.media=QPixmap.fromImage(img.scaled(1280,720,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));self.update()
    def apply(self,pref):
        self.pref=normalize(pref);self.start_media();self.tile=None
        name={"Circuito":"circuito","Nebulosa":"nebulosa","Ondas":"ondas","Hexagonal":"hexagonal","Grafito":"grafito"}.get(self.pref["texture"])
        if name:
            path=Path(__file__).resolve().parent/"assets"/"studio"/(name+".svg")
            svg=QSvgRenderer(str(path))
            if svg.isValid():
                self.tile=QPixmap(128,128);self.tile.fill(Qt.GlobalColor.transparent);p=QPainter(self.tile);svg.render(p);p.end()
        if self.pref["animated_background"] and self.isVisible():self.timer.start()
        else:self.timer.stop()
        self.update()
    def advance(self):self.phase=(self.phase+1)%128;self.update()
    def showEvent(self,e):
        super().showEvent(e)
        if self.pref["animated_background"]:self.timer.start()
        if self.movie:self.movie.start()
        if self.player:self.player.play()
    def hideEvent(self,e):
        self.timer.stop()
        if self.movie:self.movie.setPaused(True)
        if self.player:self.player.pause()
        super().hideEvent(e)
    def paintEvent(self,e):
        p=QPainter(self);c=palette(self.pref);gradient=QLinearGradient(0,0,self.width(),self.height());gradient.setColorAt(0,QColor(c["bg"]));gradient.setColorAt(1,QColor(c["panel"]));p.fillRect(self.rect(),gradient)
        if self.media and not self.media.isNull():
            aspect=Qt.AspectRatioMode.KeepAspectRatioByExpanding if self.pref["background_fit"]=="Rellenar" else Qt.AspectRatioMode.KeepAspectRatio
            pix=self.media.scaled(self.size(),aspect,Qt.TransformationMode.SmoothTransformation);p.setOpacity(self.pref["background_opacity"]/100);p.drawPixmap((self.width()-pix.width())//2,(self.height()-pix.height())//2,pix)
        if self.tile:
            p.setOpacity(.54+.36*self.pref["glow"]/100);p.drawTiledPixmap(self.rect(),self.tile)
        if self.pref["animated_background"]:
            p.setOpacity(.09);x=(self.phase/128)*self.width();g=QLinearGradient(x-130,0,x+130,0);g.setColorAt(0,Qt.GlobalColor.transparent);g.setColorAt(.5,QColor(c["accent"]));g.setColorAt(1,Qt.GlobalColor.transparent);p.fillRect(self.rect(),g)
def card(title=""):
    w=QFrame();w.setProperty("studioCard",True);l=QVBoxLayout(w);l.setContentsMargins(10,8,10,8);l.setSpacing(6)
    if title:
        label=QLabel(title);label.setProperty("sectionTitle",True);l.addWidget(label)
    return w,l
def metric(title):
    w,l=card();row=QHBoxLayout();l.addLayout(row);symbol=QLabel();symbol.setProperty("studioIcon",title);symbol.setPixmap(navigation_icon(title,ORIGINAL["accent"]).pixmap(28,28));row.addWidget(symbol);text=QVBoxLayout();row.addLayout(text,1);caption=QLabel(title);caption.setProperty("muted",True);caption.setWordWrap(True);value=QLabel("-");value.setProperty("metric",True);text.addWidget(caption);text.addWidget(value);return w,value
def scroll_page(widget):
    s=QScrollArea();s.setWidgetResizable(True);s.setFrameShape(QFrame.Shape.NoFrame);s.setWidget(widget);widget.setObjectName("studioScrollContent");widget.setAutoFillBackground(False);s.viewport().setObjectName("studioViewport");s.viewport().setAutoFillBackground(False);return s
def style(pref):
    a=normalize(pref);c=palette(a);font=a["font"].replace('"','').replace("'","").replace(";","").replace("{","").replace("}","").replace("\\","")
    # Qt selectors use a named shell and semantic properties; normal child controls remain functional.
    pad={"Compacto":4,"Estándar":6,"Amplio":10}[a["density"]]
    texture_names={"Circuito":"circuito","Nebulosa":"nebulosa","Ondas":"ondas","Hexagonal":"hexagonal","Grafito":"grafito"}
    texture=texture_names.get(a["texture"])
    texture_rule=('background-image:url("'+(ASSETS/"studio"/(texture+".svg")).as_posix()+'");background-repeat:repeat;') if texture and not a["background_enabled"] else ""
    if a["background_enabled"]:
        panel=QColor(c["panel"])
        texture_rule=f"background-color:rgba({panel.red()},{panel.green()},{panel.blue()},168);"
    return f"""
    QMainWindow {{background:{c['bg']};}}
    QWidget {{color:{c['text']};font-family:"{font}","Segoe UI";font-size:{a['font_size']}px;}}
    QFrame#titleBar {{border-bottom:1px solid {c['accent']};background:transparent;}}
    QFrame#navigationRail {{border:1px solid {c['line']};border-radius:14px;}}
    QPushButton[windowControl="true"] {{border:0;background:transparent;padding:2px;min-height:27px;}}
    QPushButton[windowControl="true"]:hover {{background:{c['card']};}}
    QPushButton[settingsTile="true"] {{text-align:left;border:0;background:transparent;font-size:{a['font_size']+5}px;font-weight:700;}}
    QLabel {{background:transparent;}}
    QFrame[studioCard="true"] {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {c['panel']},stop:1 {c['bg']});border:1px solid {c['line']};border-radius:10px;{texture_rule}}}
    QLabel[sectionTitle="true"] {{color:{c['text']};font-size:{a['font_size']+2}px;font-weight:700;padding-bottom:3px;}}
    QLabel[muted="true"] {{color:{c['muted']};}}
    QLabel[metric="true"] {{font-size:{a['font_size']+7}px;font-weight:700;}}
    QLabel#studioBrand {{font-size:{a['font_size']+11}px;font-weight:800;color:{c['accent']};}}
    QLabel#studioPage {{font-size:{a['font_size']+4}px;font-weight:700;font-style:italic;}}
    QLabel#studioSubtitle {{font-size:{max(12,a['font_size']-1)}px;color:{c['muted']};}}
    QPushButton[swatch="true"] {{padding:0;min-width:18px;min-height:18px;border-radius:9px;}}
    QSlider::groove:horizontal {{height:5px;background:{c["card"]};border-radius:2px;}}
    QSlider::sub-page:horizontal {{background:{c["accent"]};}}
    QSlider::handle:horizontal {{background:{c["text"]};width:16px;margin:-5px 0;border-radius:6px;}}
    QLabel#heroName {{font-family:"Segoe UI",sans-serif;font-size:42px;font-weight:800;color:{c['text']};}}
    QLabel#heroCaption {{font-family:"Segoe UI",sans-serif;font-size:12px;color:{c['text']};}}
    QFrame[hero="true"] {{border:0;background:transparent;}}
    QPushButton[quickAction="true"] {{text-align:left;}}
    QPushButton[chartMode="true"]:checked {{background:{c['accent']};color:{c['bg']};}}
    QPushButton {{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {c['card']},stop:1 {c['panel']});border:1px solid {c['line']};border-radius:7px;padding:{pad}px 12px;text-align:center;min-height:20px;}}
    QPushButton:hover {{background:{c['card']};border-color:{c['accent']};}}
    QPushButton:pressed,QPushButton:checked {{background:{c['card']};color:{c['accent']};border:2px solid {c['accent']};}}
    QPushButton:disabled {{color:{c['muted']};border-color:{c['muted']};}}
    QPushButton[nav="true"] {{border:1px solid transparent;background:transparent;text-align:left;padding:5px 9px;min-height:20px;font-weight:600;}}
    QPushButton[nav="true"]:checked {{border:1px solid {c['accent']};border-left:4px solid {c['accent']};background:{c['card']};color:{c['accent']};font-weight:700;}}
    QLabel[statusChip="true"] {{border:1px solid {c['line']};border-radius:6px;padding:5px 9px;background:{c['panel']};}}
    QTextBrowser[conversation="true"],QPlainTextEdit[conversation="true"] {{font-family:"Segoe UI";font-size:{a['font_size']}px;}}
    QPushButton[emergency="true"] {{border-color:{c['red']};color:{c['red']};}}
    QLineEdit,QPlainTextEdit,QTextBrowser,QDoubleSpinBox,QSpinBox,QComboBox,QFontComboBox,QTableWidget {{background:{c['panel']};border:1px solid {c['line']};border-radius:5px;padding:4px;selection-background-color:{c['card']};}}
    QPlainTextEdit {{padding:8px;}}
    QHeaderView::section {{background:{c['card']};color:{c['accent']};padding:6px;border:0;}}
    QTableWidget {{gridline-color:{c['card']};alternate-background-color:{c['card']};}}
    QTabWidget::pane {{border:1px solid {c['line']};border-radius:8px;background:transparent;}}
    QTabBar::tab {{background:{c['panel']};border:1px solid {c['line']};padding:8px 16px;border-top-left-radius:5px;border-top-right-radius:5px;}}
    QTabBar::tab:selected {{background:{c['card']};color:{c['accent']};font-weight:700;}}
    QScrollArea {{border:0;background:transparent;}}
    QWidget#studioScrollContent,QWidget#studioViewport {{background:transparent;}}
    QScrollBar:vertical {{background:{c['bg']};width:9px;}}
    QScrollBar::handle:vertical {{background:{c['muted']};border-radius:4px;min-height:24px;}}
    QCheckBox {{spacing:8px;padding:3px;}}
    QCheckBox::indicator {{width:16px;height:16px;border:1px solid {c['line']};border-radius:4px;background:{c['panel']};}}
    QCheckBox::indicator:checked {{background:{c['accent']};border:2px solid {c['panel']};}}
    QToolTip,QMenu,QComboBox QAbstractItemView {{background:{c['panel']};color:{c['text']};border:1px solid {c['line']};}}
    """
class Appearance(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.value=normalize(window.options.get("studio",{"theme":window.options.get("theme","AKIRA Original")}));self.presets=window.options.get("studio_presets",{});self.presets=self.presets if isinstance(self.presets,dict) else {};self.lock=False
        l=QVBoxLayout(self);row=QHBoxLayout();l.addLayout(row)
        left,formbox=card("01 · Apariencia Studio");row.addWidget(left,2);form=QFormLayout();formbox.addLayout(form)
        self.theme=QComboBox();self.theme.addItems(list(PRESETS));form.addRow("Tema",self.theme)
        self.texture=QComboBox();self.texture.addItems(TEXTURES);form.addRow("Textura instalada",self.texture)
        self.font=QFontComboBox();self.font.setEditable(False);form.addRow("Tipografía",self.font)
        self.font_size=QSpinBox();self.font_size.setRange(12,24);form.addRow("Tamaño de letra",self.font_size)
        from PySide6.QtWidgets import QSlider
        self.glow=QSlider(Qt.Orientation.Horizontal);self.glow.setRange(0,100);self.glow.setTracking(False);self.glow.setAccessibleName("Intensidad del brillo");form.addRow("Brillo",self.glow)
        self.background=QCheckBox("Destello ambiental animado");form.addRow(self.background)
        self.density=QComboBox();self.density.addItems(["Compacto","Estándar","Amplio"]);form.addRow("Densidad visual",self.density)
        self.media_enabled=QCheckBox("Activar fondo local personalizado");form.addRow(self.media_enabled)
        self.media_label=QLabel();self.media_label.setWordWrap(True);form.addRow("Archivo de fondo",self.media_label)
        media_buttons=QHBoxLayout();form.addRow(media_buttons)
        for caption,filters in (("Imagen","Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)"),("Video","Video (*.mp4 *.mov *.webm *.mkv)"),("GIF","GIF (*.gif)")):
            b=QPushButton(caption);b.clicked.connect(lambda checked=False,f=filters:self.choose_background(f));media_buttons.addWidget(b)
        self.fit=QComboBox();self.fit.addItems(["Rellenar","Ajustar"]);form.addRow("Encuadre del fondo",self.fit)
        self.media_opacity=QSpinBox();self.media_opacity.setRange(0,65);self.media_opacity.setSuffix("%");form.addRow("Visibilidad del fondo",self.media_opacity)
        b=QPushButton("Quitar fondo personalizado");b.clicked.connect(self.clear_background);form.addRow(b)
        self.color_buttons={}
        for k,caption in (("bg","Fondo"),("panel","Panel"),("card","Tarjetas"),("line","Bordes"),("accent","Acento"),("secondary","Secundario"),("text","Texto"),("muted","Texto secundario"),("green","Positivo"),("red","Negativo"),("gold","Advertencia")):
            b=QPushButton();b.clicked.connect(lambda checked=False,k=k:self.pick(k));self.color_buttons[k]=b;form.addRow(caption,b)
        buttons=QHBoxLayout();formbox.addLayout(buttons)
        b=QPushButton("Guardar preset");b.clicked.connect(self.save_preset);buttons.addWidget(b)
        self.preset=QComboBox();self.preset.addItems(sorted(str(k) for k in self.presets)[:20]);buttons.addWidget(self.preset)
        b=QPushButton("Cargar");b.clicked.connect(self.load_preset);buttons.addWidget(b)
        b=QPushButton("Restaurar original");b.clicked.connect(self.reset);formbox.addWidget(b)
        right,box=card("02 · Cerebro procedural");row.addWidget(right,2)
        self.preview=__import__("studio059.brain_widget",fromlist=["Brain"]).Brain(window.gestures);box.addWidget(self.preview,1)
        f=QFormLayout();box.addLayout(f);self.avatar_shape=QComboBox();self.avatar_shape.addItems(SHAPES);f.addRow("Forma del avatar",self.avatar_shape)
        self.state=QComboBox();self.state.addItems(list(CONTEXTS));f.addRow("Vista previa de expresión",self.state)
        self.auto=QCheckBox("Gestos autónomos por contexto");f.addRow(self.auto);self.learn=QCheckBox("Crear y guardar nuevas variaciones");f.addRow(self.learn)
        self.motion=QSpinBox();self.motion.setRange(0,100);self.motion.setSuffix("%");f.addRow("Intensidad",self.motion)
        self.speed=QSpinBox();self.speed.setRange(50,180);self.speed.setSuffix("%");f.addRow("Velocidad",self.speed)
        self.fps=QComboBox();self.fps.addItems(["5","10","15","20","30","60"]);self.fps.setCurrentText(window.fps.currentText());f.addRow("FPS",self.fps)
        self.library_info=QLabel();self.library_info.setWordWrap(True);box.addWidget(self.library_info)
        self.library=QComboBox();box.addWidget(self.library)
        r=QHBoxLayout();box.addLayout(r)
        b=QPushButton("Actualizar biblioteca");b.clicked.connect(self.refresh_library);r.addWidget(b)
        b=QPushButton("Reproducir guardado");b.clicked.connect(self.play_saved);r.addWidget(b)
        b=QPushButton("Crear variación");b.clicked.connect(self.generate);r.addWidget(b)
        b=QPushButton("Borrar gestos guardados");b.clicked.connect(self.clear_library);box.addWidget(b)
        self.load_controls();self.refresh_library()
        self.theme.currentTextChanged.connect(self.change_theme);self.state.currentTextChanged.connect(self.preview.set_state)
        self.fps.currentTextChanged.connect(lambda s:window.fps.setCurrentText(s));window.fps.currentTextChanged.connect(self.fps.setCurrentText)
        for widget in (self.avatar_shape,self.texture,self.font,self.font_size,self.glow,self.background,self.auto,self.learn,self.motion,self.speed,self.density,self.media_enabled,self.fit,self.media_opacity):
            signal=widget.currentFontChanged if widget is self.font else widget.currentTextChanged if isinstance(widget,QComboBox) else widget.toggled if isinstance(widget,QCheckBox) else widget.valueChanged
            signal.connect(self.changed)
    def load_controls(self):
        self.lock=True;v=self.value
        self.avatar_shape.setCurrentText(v["avatar_shape"]);self.theme.setCurrentText(v["theme"]);self.texture.setCurrentText(v["texture"]);self.font.setCurrentFont(QFont(v["font"]));self.font_size.setValue(v["font_size"]);self.glow.setValue(v["glow"]);self.background.setChecked(v["animated_background"]);self.auto.setChecked(v["autonomous"]);self.learn.setChecked(v["learn"]);self.motion.setValue(v["motion"]);self.speed.setValue(v["speed"]);self.density.setCurrentText(v["density"]);self.media_enabled.setChecked(v["background_enabled"]);self.fit.setCurrentText(v["background_fit"]);self.media_opacity.setValue(v["background_opacity"]);self.media_label.setText("Fondo importado · "+v["background_file"][-12:] if v["background_file"] else "Original");self.update_colors();self.lock=False
    def update_colors(self):
        for k,b in self.color_buttons.items():
            c=palette(self.value)[k]
            if b.property('swatch'):b.setText('');b.setToolTip(k+' · '+c);b.setStyleSheet('background:'+c+';border:1px solid #8cabb8;border-radius:13px;padding:0;')
            else:b.setText(c);b.setStyleSheet("border:2px solid "+c+";")
    def choose_background(self,filters):
        path,_=QFileDialog.getOpenFileName(self,"Elige un fondo local (máx. 96 MiB)","",filters)
        if not path:return
        try:self.value["background_file"]=import_media(self.window.store.root,path);self.value["background_enabled"]=True;self.load_controls();self.changed()
        except (OSError,ValueError) as e:self.media_label.setText(str(e))
    def clear_background(self):
        self.value["background_file"]="";self.value["background_enabled"]=False;self.load_controls();self.changed()
    def pick(self,k):
        c=QColorDialog.getColor(QColor(palette(self.value)[k]),self,"Color "+k)
        if c.isValid():self.value["colors"][k]=c.name();self.changed()
    def change_theme(self,name):
        if self.lock:return
        self.value["theme"]=name;self.value["colors"]={};self.changed()
    def changed(self,*args):
        if self.lock:return
        self.value=normalize({**self.value,"avatar_shape":self.avatar_shape.currentText(),"theme":self.theme.currentText(),"texture":self.texture.currentText(),"font":self.font.currentFont().family(),"font_size":self.font_size.value(),"glow":self.glow.value(),"animated_background":self.background.isChecked(),"autonomous":self.auto.isChecked(),"learn":self.learn.isChecked(),"motion":self.motion.value(),"speed":self.speed.value(),"density":self.density.currentText(),"background_enabled":self.media_enabled.isChecked(),"background_fit":self.fit.currentText(),"background_opacity":self.media_opacity.value()})
        self.update_colors();self.window.options["studio"]=self.value;self.window.apply_appearance()
        if self.window.studio_surface.media_error:self.media_label.setText(self.window.studio_surface.media_error)
    def reset(self):self.value=normalize({});self.load_controls();self.changed()
    def save_preset(self):
        name,ok=QInputDialog.getText(self,"Preset","Nombre:")
        name=name.strip()[:48]
        if not ok or not name:return
        if len(self.presets)>=20 and name not in self.presets:return
        self.presets[name]=normalize(self.value);self.window.options["studio_presets"]=self.presets;self.preset.clear();self.preset.addItems(sorted(self.presets));self.preset.setCurrentText(name);self.window.save()
    def load_preset(self):
        if self.preset.currentText() in self.presets:self.value=normalize(self.presets[self.preset.currentText()]);self.load_controls();self.changed()
    def refresh_library(self):
        lib=self.window.gestures;self.library.clear()
        for key,g in lib.rows.items():self.library.addItem(g.name,key)
        self.library_info.setText(f"{len(lib.rows)}/{lib.LIMIT} gestos persistentes · {lib.reused} reutilizaciones en esta sesión"+(" · "+lib.error if lib.error else ""))
    def play_saved(self):
        g=self.window.gestures.rows.get(self.library.currentData())
        if g:self.preview.motion.active=[(time.monotonic(),g)];self.preview.motion.set_state(g.context);self.preview.motion.active=[(time.monotonic(),g)];self.preview.state=g.context;self.preview.update()
    def generate(self):
        self.preview.motion.trigger(self.state.currentText());self.refresh_library()
    def clear_library(self):
        if QMessageBox.question(self,"Biblioteca","¿Eliminar únicamente los gestos guardados?")==QMessageBox.StandardButton.Yes:
            try:self.window.gestures.clear();self.refresh_library()
            except OSError:self.library_info.setText("No se pudo escribir la biblioteca.")
def install_shell(window,base,layout,title):
    # Keep every existing tab widget and its signal connections. Navigation becomes vertical.
    title.setObjectName("studioBrand");title.setStyleSheet("");title.setText("AKIRA "+__import__("akira_version").DISPLAY_VERSION)
    layout.removeWidget(title);title_bar=QFrame();title_bar.setObjectName('titleBar');brand=QHBoxLayout(title_bar);brand.setContentsMargins(8,2,8,7);brand.setSpacing(12);logo=QLabel();logo.setPixmap(QIcon(str(ASSETS/"akira.ico")).pixmap(46,46));brand.addWidget(logo);identity=QVBoxLayout();identity.setSpacing(0);identity.addWidget(title);edition=QLabel("STUDIO · CLEANROOM EDITION");edition.setProperty("muted",True);identity.addWidget(edition);brand.addLayout(identity);brand.addSpacing(18);layout.insertWidget(0,title_bar)
    for i in range(layout.count()):
        widget=layout.itemAt(i).widget()
        if isinstance(widget,QLabel) and widget.text().startswith('MT5') and 'Detección automática' in widget.text():widget.hide()
    window.tabs.tabBar().hide();layout.removeWidget(window.tabs)
    # Move the original header and live status widgets into compact rows.
    layout.removeWidget(window.account_label);layout.removeWidget(window.status)
    heading=QVBoxLayout();heading.setSpacing(0);window.page_title=QLabel();window.page_title.setObjectName("studioPage");heading.addWidget(window.page_title);window.page_subtitle=QLabel();window.page_subtitle.setObjectName('studioSubtitle');heading.addWidget(window.page_subtitle);brand.addLayout(heading,1);window.account_label.setProperty("statusChip",True);window.account_label.setMaximumWidth(220);window.account_label.setWordWrap(False);window.account_label.setText('Cuenta: sin lectura');brand.addWidget(window.account_label)
    window.header_alerts=QPushButton();window.header_alerts.setIcon(navigation_icon("Notificaciones",palette(window.options.get("studio",{}))["accent"]));window.header_alerts.setIconSize(QSize(22,22));window.header_alerts.setToolTip("Notificaciones de esta sesión");window.header_alerts.setAccessibleName("Notificaciones");window.header_alerts.clicked.connect(window.show_notifications);brand.addWidget(window.header_alerts)
    body=QHBoxLayout();body.setSpacing(10);layout.addLayout(body,1);rail,nav=card();rail.setObjectName('navigationRail');rail.setMinimumWidth(184);rail.setMaximumWidth(202);body.addWidget(rail)
    group=QButtonGroup(window);group.setExclusive(True);window.nav_buttons=[]

    for i in range(window.tabs.count()):
        label=window.tabs.tabText(i);b=QPushButton(label);b.setIcon(navigation_icon(label,palette(window.options.get("studio",{}))["accent"]));b.setIconSize(QSize(21,21));b.setProperty("nav",True);b.setCheckable(True);group.addButton(b,i);nav.addWidget(b);window.nav_buttons.append(b)
        if i in (6,14):b.hide()
    group.idClicked.connect(window.tabs.setCurrentIndex);nav.addStretch();window.hide_amounts.setText('Ocultar importes');nav.addWidget(window.hide_amounts);pin=QPushButton('PIN de cuenta');pin.setIcon(navigation_icon('Sistema y privacidad',palette(window.options.get('studio',{}))['accent']));pin.clicked.connect(window.configure_pin);nav.addWidget(pin);body.addWidget(window.tabs,1)
    def selected(i):
        if i<0:return
        page=window.tabs.tabText(i);detail={"Inicio":"Panel principal","Mercado":"Análisis técnico y de contexto","Operaciones":"Gestión y ejecución","Cuenta MT5":"Conexión y cuentas","Fuentes y liquidez":"Proveedores y calidad de mercado","Investigación":"Noticias y análisis avanzado","IA y voz":"Asistente inteligente","Ajustes":"Configuración","Informes":"Reportes y actividad","Rendimiento":"Métricas y evolución","Registros":"Eventos y auditoría","Sistema y privacidad":"Seguridad y datos","Apariencia":"Personalización"}.get(page,"")
        public=[0,1,2,3,4,5,7,8,9,10,11,12,13];parent=7 if i==6 else 8 if i==14 else i
        window.nav_buttons[parent].setChecked(True);number=public.index(parent)+1 if parent in public else 0
        window.page_title.setText(f"{number:02d} · {page.upper()}"+(" / "+detail if detail else ""));window.page_title.setWordWrap(True)
        window.page_subtitle.setText({'Inicio':'Inteligencia de Trading · BTC / ORO · REAL / DEMO','Mercado':'Gráficos · Indicadores · Estructura · Liquidez · Correlaciones','IA y voz':'Cerebro AKIRA · Voz · Conversación natural'}.get(page,'AKIRA · '+detail))
    window.tabs.currentChanged.connect(selected);selected(window.tabs.currentIndex())
    footer,foot=card();foot.setContentsMargins(10,4,10,4);line=QHBoxLayout();line.setSpacing(15);foot.addLayout(line);line.addWidget(QLabel("Estado del sistema"));window.status.setMaximumHeight(40);line.addWidget(window.status,2);line.addWidget(window.connection_badge,1);window.model_badge=QLabel("IA: iniciando");line.addWidget(window.model_badge,1);line.addWidget(window.internet_badge,1);layout.addWidget(footer)
    from .diagram_layout import apply_reference_layout
    apply_reference_layout(window)
    from .reference_pages import install_pages
    install_pages(window)

def compact_actions(layout,columns=3):
    """Reflow adjacent buttons, preserving the original widgets and connections."""
    groups=[];run=[]
    for i in range(layout.count()):
        item=layout.itemAt(i);w=item.widget()
        if isinstance(w,QPushButton):run.append(w)
        else:
            if len(run)>1:groups.append(run)
            run=[]
    if len(run)>1:groups.append(run)
    for group in groups:
        at=layout.indexOf(group[0]);grid=QGridLayout();grid.setHorizontalSpacing(8);grid.setVerticalSpacing(7)
        for i,w in enumerate(group):
            layout.removeWidget(w);grid.addWidget(w,i//columns,i%columns)
        layout.insertLayout(at,grid)
def compact_fields(layout):
    """Pair existing labels with controls into a two-column form rather than full-width strips."""
    pairs=[]
    for i in range(layout.count()-1):
        a=layout.itemAt(i).widget();b=layout.itemAt(i+1).widget()
        if isinstance(a,QLabel) and isinstance(b,(QComboBox,QLineEdit,QDoubleSpinBox,QSpinBox,QFontComboBox)):pairs.append((a,b))
    for a,b in pairs:
        at=layout.indexOf(a);layout.removeWidget(a);layout.removeWidget(b);row=QHBoxLayout();a.setWordWrap(True);row.addWidget(a,2);row.addWidget(b,3);layout.insertLayout(at,row)

