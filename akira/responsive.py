"""Reflow existing widgets without reconstructing controls or losing signals."""
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QWidget,QGridLayout,QLayout,QSizePolicy
from .layout_policy import columns_for_width


class ResponsiveGrid(QWidget):
    def __init__(self,min_cell=170,max_columns=6,parent=None):
        super().__init__(parent)
        self.min_cell=min_cell;self.max_columns=max_columns;self.cells=[];self.columns=0
        self.grid=QGridLayout(self);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(8)
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)

    def addWidget(self,widget):
        widget.setMinimumWidth(0);self.cells.append(widget);self.reflow(force=True)

    def minimumSizeHint(self):return QSize(0,0)

    def reflow(self,force=False):
        cols=columns_for_width(self.width(),self.min_cell,self.max_columns,self.grid.horizontalSpacing())
        if not force and cols==self.columns:return
        for widget in self.cells:self.grid.removeWidget(widget)
        for i in range(self.max_columns):self.grid.setColumnStretch(i,0)
        for i,widget in enumerate(self.cells):self.grid.addWidget(widget,i//cols,i%cols)
        for i in range(min(cols,len(self.cells))):self.grid.setColumnStretch(i,1)
        self.columns=cols;self.updateGeometry()

    def resizeEvent(self,event):
        super().resizeEvent(event);self.reflow()
