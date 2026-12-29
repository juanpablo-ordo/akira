"""Local layout preferences only. Never stores account data or button actions."""
import json
import re
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView,QColorDialog,QDialog,QDialogButtonBox,
    QHBoxLayout,QLabel,QListWidget,QListWidgetItem,QMenu,QPushButton,QVBoxLayout,QBoxLayout,QGridLayout)
from studio_widgets import button

def valid(data,keys):
    return isinstance(data,list) and all(isinstance(k,str) for k in data) and sorted(data)==sorted(keys)

def read(store,key,default):
    try:return json.loads(store.value('portal/'+key,''))
    except (TypeError,ValueError):return default

def write(store,key,value):
    store.setValue('portal/'+key,json.dumps(value))
    store.sync()

def apply_button(b,data):
    color=data.get('color') if isinstance(data,dict) else None
    if not isinstance(color,str) or not re.fullmatch('#[0-9a-fA-F]{6}',color):
        b.setStyleSheet(b._base_style)
        return
    radius=data.get('radius',8)
    if radius not in (0,8,16):radius=8
    tint=QColor(color)
    bg=tint.darker(275).name()
    border=tint.lighter(135).name()
    b.setStyleSheet(f'''QPushButton {{background:{bg};color:white;border:1px solid {border};border-radius:{radius}px;}}
        QPushButton:hover,QPushButton:checked {{background:{tint.darker(170).name()};border:2px solid white;}}
        QPushButton:pressed {{background:#091223;}}
        QPushButton:disabled {{background:#192434;border-color:#435268;color:#71849b;}}''')

def controls(w):
    # Index once at construction, before user layout changes. The same widget
    # retains its signal, accessibility, enabled state and confirmations.
    return [b for b in w.surface.findChildren(QPushButton) if b.window() is w]

def find_box(layout,b):
    if layout is None:return
    if layout.indexOf(b)>=0 and isinstance(layout,(QBoxLayout,QGridLayout)):return layout
    for idx in range(layout.count()):
        item=layout.itemAt(idx)
        if item.layout():
            sub=find_box(item.layout(),b)
            if sub is not None:return sub

def place(group,order):
    layout,items,slots=group
    if not valid(order,items):return
    for b in items.values():layout.removeWidget(b)
    for key,slot in zip(order,slots):
        if isinstance(layout,QGridLayout):layout.addWidget(items[key],*slot)
        else:layout.insertWidget(slot[0],items[key],slot[1],slot[2])

def menu(w,key,b,pos):
    store=w._layout_file
    name='style/'+key
    data=read(store,name,{})
    if not isinstance(data,dict):data={}
    popup=QMenu(w)
    paint=popup.addAction('Elegir color…')
    detach=popup.addAction('Quitar acceso flotante' if key in w._pins else 'Crear acceso flotante para arrastrar')
    shapes={popup.addAction(label):radius for label,radius in [('Recto',0),('Redondeado',8),('Cápsula',16)]}
    reset=popup.addAction('Recuperar estilo original')
    group=w._button_groups.get(key)
    moves={}
    if group:
        popup.addSeparator()
        order=read(store,'order/'+group[0],[])
        if not valid(order,group[1][1]):order=list(group[1][1])
        i=order.index(key)
        if i:moves[popup.addAction('Mover al lugar anterior')]=i-1
        if i+1<len(order):moves[popup.addAction('Mover al lugar siguiente')]=i+1
    choice=popup.exec(b.mapToGlobal(pos))
    popup.deleteLater()
    if not choice:return
    if choice==detach:
        if key in w._pins:w._pins[key].remove()
        else:pin(w,key,b,[.5,.5])
        return
    if choice in moves:
        j=moves[choice]
        order[i],order[j]=order[j],order[i]
        place(group[1],order)
        write(store,'order/'+group[0],order)
        return
    if choice==paint:
        color=QColorDialog.getColor(QColor(data.get('color','#3385da')),w,'Color del botón')
        if not color.isValid():return
        data['color']=color.name()
    elif choice in shapes:
        data.setdefault('color',w._visual_studio.get('accent','#3385da'))
        data['radius']=shapes[choice]
    elif choice==reset:data={}
    apply_button(b,data)
    write(store,name,data)

def install(w):
    w._pins={}
    w._button_groups={}
    w._portal_buttons={}
    boxes={}
    # Preserve 1.0.9 control indices while adding new shortcuts.
    original=0
    for idx,b in enumerate(controls(w)):
        if b.property('new_key'):key=str(b.property('new_key'))
        else:
            key='b'+str(original)
            original+=1
        b._base_style=b.styleSheet()
        w._portal_buttons[key]=b
        data=read(w._layout_file,'style/'+key,{})
        if data:apply_button(b,data)
        b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        b.customContextMenuRequested.connect(lambda pos,k=key,b=b:menu(w,k,b,pos))
        box=find_box(b.parentWidget().layout(),b)
        if box is not None:boxes.setdefault(box,{})[key]=b
    for box,items in boxes.items():
        if len(items)<2:continue
        items=dict(sorted(items.items(),key=lambda pair:box.indexOf(pair[1])))
        slots=[]
        for b in items.values():
            i=box.indexOf(b)
            slots.append(box.getItemPosition(i) if isinstance(box,QGridLayout)
                         else (i,box.stretch(i),box.itemAt(i).alignment()))
        group=next(iter(items))
        value=(box,items,slots)
        for k in items:w._button_groups[k]=(group,value)
        place(value,read(w._layout_file,'order/'+group,[]))
    w._metric_original=list(w.metrics)
    apply(w,read(w._layout_file,'arrangement',{}))
    for key,b in w._portal_buttons.items():
        point=read(w._layout_file,'pin/'+key,None)
        if point:pin(w,key,b,point)

def apply(w,state):
    if not isinstance(state,dict):return
    order=state.get('metrics')
    if valid(order,w.metrics):
        w.metrics={key:w.metrics[key] for key in order}
        w._metric_columns=0
        w.responsive()
    columns=state.get('home')
    if not (isinstance(columns,list) and len(columns)==2 and all(isinstance(x,list) and x for x in columns)
            and valid(columns[0]+columns[1],w._home_cards)):return
    for i,col in enumerate(columns):
        box=w.home_split.widget(i).layout()
        for key in col:
            card,stretch=w._home_cards[key]
            box.addWidget(card,stretch)
            card.show()

def editor(w):
    modal=QDialog(w)
    modal.setWindowTitle('AKIRA   /   Distribución del portal')
    modal.resize(730,470)
    outer=QVBoxLayout(modal)
    note=QLabel('Arrastra los paneles de Inicio entre columnas. Ordena las métricas dentro de su lista. Haz clic derecho sobre un botón del portal para cambiar su estilo, moverlo dentro del grupo o crear un acceso flotante que puedes arrastrar a cualquier punto de la ventana.')
    note.setWordWrap(True)
    outer.addWidget(note)
    row=QHBoxLayout()
    outer.addLayout(row)
    lists=[]
    for i,title in enumerate(('Izquierda','Derecha','Métricas')):
        box=QVBoxLayout()
        row.addLayout(box)
        box.addWidget(QLabel(title))
        items=QListWidget()
        items.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop if i<2 else QAbstractItemView.DragDropMode.InternalMove)
        items.setDefaultDropAction(Qt.DropAction.MoveAction)
        items.setSpacing(5)
        box.addWidget(items)
        lists.append(items)
    def fill(columns,metrics):
        for lst,keys in zip(lists,[*columns,metrics]):
            lst.clear()
            for key in keys:
                text=w.metrics[key].name_label.text() if key in w.metrics else w._home_cards[key][0].title.text()
                item=QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole,key)
                lst.addItem(item)
    default=[['activity','coverage'],['system','quick','resource']]
    saved=read(w._layout_file,'arrangement',{})
    cols=saved.get('home') if isinstance(saved,dict) else None
    if not (isinstance(cols,list) and len(cols)==2 and all(isinstance(x,list) for x in cols) and valid(cols[0]+cols[1],w._home_cards)):cols=default
    fill(cols,list(w.metrics))
    err=QLabel()
    outer.addWidget(err)
    footer=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
    footer.button(QDialogButtonBox.StandardButton.Ok).setText('Aplicar')
    footer.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
    outer.addWidget(button('Restablecer distribución',lambda:fill(default,w._metric_original)))
    outer.addWidget(footer)
    def save():
        a,b,m=[[lst.item(i).data(Qt.ItemDataRole.UserRole) for i in range(lst.count())] for lst in lists]
        if not a or not b or not valid(a+b,w._home_cards) or not valid(m,w.metrics):
            err.setText('Mantén al menos un panel por columna y separa las métricas de los paneles.')
            return
        state={'home':[a,b],'metrics':m}
        apply(w,state)
        write(w._layout_file,'arrangement',state)
        modal.accept()
    footer.accepted.connect(save)
    footer.rejected.connect(modal.reject)
    modal.exec()
    modal.deleteLater()

class Pin(QPushButton):
    """A movable shortcut inherits the real control and its availability."""
    def __init__(self,w,key,original,point):
        super().__init__(w.surface)
        self.host=w
        self.key=key
        self.original=original
        self.point=point
        self.anchor=None
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.options)
        self.clicked.connect(self.invoke)
        self.sync()

    def options(self,pos):
        menu=QMenu(self)
        remove=menu.addAction('Quitar acceso flotante')
        if menu.exec(self.mapToGlobal(pos))==remove:self.remove()
        menu.deleteLater()

    def remove(self):
        self.host._pins.pop(self.key,None)
        write(self.host._layout_file,'pin/'+self.key,None)
        self.hide()
        self.deleteLater()

    def invoke(self):
        if self.original.isVisibleTo(self.host) and self.original.isEnabled():
            self.original.click()
        self.sync()

    def bounds(self):
        return max(1,self.host.surface.width()-self.width()),max(1,self.host.surface.height()-self.height())

    def sync(self):
        if self.anchor is not None:return
        b=self.original
        if not b.isVisibleTo(self.host):
            self.hide()
            return
        self.setText(b.text())
        self.setIcon(b.icon())
        self.setToolTip('Arrastra para mover. Clic derecho para quitar.')
        self.setEnabled(b.isEnabled())
        if self.styleSheet()!=b.styleSheet():self.setStyleSheet(b.styleSheet())
        self.resize(min(390,max(92,self.sizeHint().width()+16)),max(36,self.sizeHint().height()))
        x,y=self.bounds()
        self.move(round(self.point[0]*x),round(self.point[1]*y))
        self.show()
        self.raise_()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.anchor=event.globalPosition().toPoint()
            self.before=self.pos()
            self.moving=False
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.anchor is not None:
            delta=event.globalPosition().toPoint()-self.anchor
            if delta.manhattanLength()>5:self.moving=True
            if self.moving:
                self.setDown(False)
                x,y=self.bounds()
                pos=self.before+delta
                self.move(max(0,min(x,pos.x())),max(0,min(y,pos.y())))
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if self.anchor is not None and event.button()==Qt.MouseButton.LeftButton:
            self.anchor=None
            if self.moving:
                x,y=self.bounds()
                self.point=[self.x()/x,self.y()/y]
                write(self.host._layout_file,'pin/'+self.key,self.point)
                self.setDown(False)
                event.accept()
                return
        super().mouseReleaseEvent(event)

def pin(w,key,b,point):
    if not isinstance(point,list) or len(point)!=2 or not all(type(v) in (float,int) and 0<=v<=1 for v in point):return
    if key in w._pins:return
    w._pins[key]=Pin(w,key,b,point)
    write(w._layout_file,'pin/'+key,point)
