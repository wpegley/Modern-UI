# ***********************************************************************
# *                                                                     *
# * Copyright (c) 2019 Hakan Seven <hakanseven12@gmail.com>             *
# *                                                                     *
# * This program is free software; you can redistribute it and/or modify*
# * it under the terms of the GNU Lesser General Public License (LGPL)  *
# * as published by the Free Software Foundation; either version 3 of   *
# * the License, or (at your option) any later version.                 *
# * for detail see the LICENCE text file.                               *
# *                                                                     *
# * This program is distributed in the hope that it will be useful,     *
# * but WITHOUT ANY WARRANTY; without even the implied warranty of      *
# * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the       *
# * GNU Library General Public License for more details.                *
# *                                                                     *
# * You should have received a copy of the GNU Library General Public   *
# * License along with this program; if not, write to the Free Software *
# * Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307*
# * USA                                                                 *
# *                                                                     *
# ***********************************************************************

"""
This class makes by hides the FreeCAD docks (sidebars), by default. 
When the mouse moves towards them, they become visible.
"""

import FreeCADGui,FreeCAD
from PySide import QtCore, QtGui, QtWidgets
from menu.common import createButton
import os

mw = FreeCADGui.getMainWindow()
params = FreeCAD.ParamGet("User parameter:BaseApp/ModernUI")
path = os.path.dirname(__file__) + "/../Resources/icons/"

class ModernDock(QtCore.QObject):
    side = False
    docked = True
    target = None
    autoHide = 1
    title = None
    minimizeBtn = None

    def __init__(self, dock):
        super(ModernDock, self).__init__(dock)
        self.setObjectName(dock.objectName()+"pin")

        self.orgHeight = dock.sizeHint().height()
        self.orgWidth = dock.sizeHint().width()

        mw.mainWindowClosed.connect(self.onClose)
        dock.topLevelChanged.connect(self.onChange)

        if dock.windowTitle().replace('&', '') == "Combo View":
            tab = dock.findChildren(QtWidgets.QTabWidget,"combiTab")[0]
            tab.currentChanged.connect(self.pin)

        dock.installEventFilter(self)
        mw.installEventFilter(self)
        area = mw.dockWidgetArea(dock)
        self.visible = dock.features()

        self.redesignTitlebar(dock)
        if collapsible(area):
            wrapNarrow(dock)
        self.collapsedDock(dock, area)
        # a panel is often created first and docked a moment later (Clipping,
        # task tools): decide again once it lands on a side
        dock.dockLocationChanged.connect(self.onArea)

    def onArea(self, area):
        if self.target.isFloating() or area == QtCore.Qt.NoDockWidgetArea:
            return
        if collapsible(area):
            wrapNarrow(self.target)
            if self.autoHide:
                QtCore.QTimer.singleShot(0, lambda: self.collapsedDock(self.target, area))
        else:
            self.collapsedDock(self.target, area)      # opens it, normal size

    def redesignTitlebar(self, dock):
        btnSize = QtCore.QSize(16, 16)
        title = QtWidgets.QLabel(dock.windowTitle())
        closeBtn = QtWidgets.QToolButton()
        closeBtn.setFixedSize(btnSize)
        Icon = QtGui.QIcon(path+'Hide')
        closeBtn.setIcon(Icon)
        closeBtn.setIconSize(btnSize)
        closeBtn.clicked.connect(self.hide)
        minimizeBtn = QtWidgets.QToolButton()
        Icon = QtGui.QIcon(path+'Pin')
        minimizeBtn.setIcon(Icon)
        minimizeBtn.setFixedSize(btnSize)
        minimizeBtn.clicked.connect(self.pin)
        layout = QtWidgets.QHBoxLayout()
        layout.addWidget(title)
        layout.addWidget(minimizeBtn)
        layout.addWidget(closeBtn)
        title_bar = QtWidgets.QWidget()
        title_bar.setLayout(layout)
        dock.setTitleBarWidget(title_bar)

        self.minimizeBtn = minimizeBtn
        self.target = dock
        self.title = title

    def pin(self):
        area = mw.dockWidgetArea(self.target)

        for dockWid in mw.findChildren(QtWidgets.QDockWidget):
            # the ribbon can share this side now; it has no collapse helper
            if not managed(dockWid) or area == QtCore.Qt.NoDockWidgetArea: continue
            if dockWid.isVisible and (mw.dockWidgetArea(dockWid) is area):
                if self.autoHide or dockWid.isFloating():
                    self.disableCollapsing(dockWid)
                    params.SetString(self.objectName()+'status', 'True')
                else:
                    self.enableCollapsing(dockWid)
                    params.SetString(self.objectName()+'status', 'False')
        self.autoHide = (self.autoHide + 1) % 2
    
    def onChange(self):
        if self.autoHide and self.target.isFloating():
            self.disableCollapsing(self.target)
        else:
            self.enableCollapsing(self.target)

    def disableCollapsing(self, dock):
        object = _pinOf(dock)
        if object is None: return          # no helper on this dock (yet)
        Icon = QtGui.QIcon(path+'UnPin')
        object.minimizeBtn.setIcon(Icon)
        self.openDock(dock)
        # pinned open: free to resize both ways (a minimum of the old width
        # stopped docks on that side from ever getting narrower)
        dock.setMinimumSize(0, 0)
        dock.setMaximumSize(16777215, 16777215)
        try: dock.removeEventFilter(object)
        except Exception: pass
        
    def enableCollapsing(self, dock):
        object = _pinOf(dock)
        if object is None: return          # no helper on this dock (yet)
        Icon = QtGui.QIcon(path+'Pin')
        object.minimizeBtn.setIcon(Icon)
        self.orgHeight = dock.size().height()
        self.orgWidth = dock.size().width()
        try: dock.installEventFilter(object)
        except Exception: pass

    def eventFilter(self, source, event):
        area = mw.dockWidgetArea(self.target)

        if source is mw and event.type() == QtCore.QEvent.Type.ChildAdded:
            if isinstance(event.child(), QtWidgets.QDockWidget):
                # let the new panel get its name and its side first
                QtCore.QTimer.singleShot(0, attachNew)
            return True

        elif source is self.target:
            if event.type() == QtCore.QEvent.Type.Resize:
                # remember the size the user drags an open dock to
                if not self.docked and not self.target.isFloating():
                    s = event.size()
                    if s.width() > 40:
                        self.orgWidth = s.width()
                        # tabs in one group share one open width
                        for t in mw.tabifiedDockWidgets(self.target):
                            o = _pinOf(t)
                            if o is not None: o.orgWidth = s.width()
                    if s.height() > 40: self.orgHeight = s.height()
                return False
            if (event.type() == QtCore.QEvent.Type.Enter) or \
                (self.target.isFloating() and self.docked):
                for dockWid in mw.findChildren(QtWidgets.QDockWidget):
                    if not managed(dockWid) or area == QtCore.Qt.NoDockWidgetArea: continue
                    if dockWid.isVisible and (mw.dockWidgetArea(dockWid) is area):
                        if dockWid.isFloating() == False:
                            self.openDock(dockWid)
                return True

            elif event.type() == QtCore.QEvent.Type.Leave:
                hover = mw.findChild(QtCore.QObject, "MUITabHover")
                if hover is not None:
                    # going from the dock onto its tabs must not snap it shut
                    hover._area = area
                    hover._closer.start(CLOSE_MS)
                    return True
                for dockWid in mw.findChildren(QtWidgets.QDockWidget):
                    if not managed(dockWid) or area == QtCore.Qt.NoDockWidgetArea: continue
                    if dockWid.isVisible and (mw.dockWidgetArea(dockWid) is area):
                        if dockWid.isFloating() == False:
                            self.collapsedDock(dockWid, area)
                return True
        """
        elif event.type() is QtCore.QEvent.User:
            report = mw.findChildren(QtWidgets.QDockWidget, "Report view")[0]
            msgType = event.messageType()
            if msgType == ReportHighlighter.Error or msgType == ReportHighlighter.Warning:
                self.openDock(report)
            return True
        """
        return super(ModernDock, self).eventFilter(source, event)

    def openDock(self, dock):
        dock.setFeatures(self.visible)
        object = _pinOf(dock)
        if object is None: return          # no helper on this dock (yet)
        title = dock.windowTitle().replace('&', '')
        object.title.setText(title)
        self.docked = False
        # Open = resizable. Clamping min/max to the remembered size locked the
        # whole column (docks on one side share a width) so nothing on that
        # side could be dragged. Restore the size once, then free it.
        dock.setMinimumSize(0, 0)
        dock.setMaximumSize(16777215, 16777215)
        if getattr(self, "side", False):
            mw.resizeDocks([dock], [self.orgWidth], QtCore.Qt.Horizontal)
        elif hasattr(self, "orgHeight"):
            mw.resizeDocks([dock], [self.orgHeight], QtCore.Qt.Vertical)

    def collapsedDock(self, dock, area):
        if not collapsible(area):
            # this side doesn't auto-hide: make sure it's open and normal
            self.side = area in (QtCore.Qt.LeftDockWidgetArea, QtCore.Qt.RightDockWidgetArea)
            self.docked = False
            dock.setFeatures(self.visible)
            dock.setMinimumSize(0, 0)
            dock.setMaximumSize(16777215, 16777215)
            pins = mw.findChildren(QtCore.QObject, dock.objectName()+"pin")
            if pins: pins[0].title.setText(dock.windowTitle().replace('&', ''))
            return
        self.side = False
        self.docked = True
        TBHeight = 24

        if (area is QtCore.Qt.LeftDockWidgetArea) or \
            (area is QtCore.Qt.RightDockWidgetArea):
            self.side = True
            object = _pinOf(dock)
            if object is None: return      # no helper on this dock (yet)
            text = dock.windowTitle().replace('&', '')
            title = "\n".join(text) + " "
            object.title.setText(title)
            features = QtWidgets.QDockWidget.DockWidgetFeatures(
                self.visible | QtWidgets.QDockWidget.DockWidgetVerticalTitleBar)
            dock.setFeatures(features)
        self.modifyDock(dock, TBHeight, TBHeight)

    def modifyDock(self, dock, width, height):
        if self.side:
            dock.setMinimumWidth(width-1)
            dock.setMaximumWidth(width)
            dock.setMinimumHeight(0)
            dock.setMaximumHeight(5000)
        else:
            dock.setMinimumHeight(height-1)
            dock.setMaximumHeight(height)
            dock.setMinimumWidth(0)
            dock.setMaximumWidth(5000)

    def hide(self):
        self.target.hide()

    def onClose(self):
        self.deleteLater()

SIDES = {"Left": QtCore.Qt.LeftDockWidgetArea, "Right": QtCore.Qt.RightDockWidgetArea,
         "Top": QtCore.Qt.TopDockWidgetArea, "Bottom": QtCore.Qt.BottomDockWidgetArea}


CLOSE_MS = 700       # delay before an auto-hide side closes after the mouse leaves
GRAB_MARGIN = 14     # px around an open side that still count as "on it" (resize handle)


def collapsible(area):
    """Sides whose docks auto-hide (param AutoHideSides, default the right
    side only: the left holds the ribbon, Tasks and Properties, always open)."""
    sides = params.GetString("AutoHideSides", "Right").split("|")
    return any(SIDES.get(s.strip()) == area for s in sides)


FREECAD_PANELS = ("Tasks", "Combo View", "Model", "Tree view", "Property view", "Report view",
                  "Python console", "Selection view", "DAG View", "Workbench")


def wrapNarrow(dock):
    """Let an auto-hide dock be narrower than its contents. A dock can't be
    smaller than its widget's minimum, so a wide form (FreeCAD's Clipping)
    kept the whole tab group from collapsing or being dragged narrow. In a
    scroll area the contents scroll instead."""
    inner = dock.widget()
    if inner is None or isinstance(inner, QtWidgets.QScrollArea) or inner.property("mui_wrapped"):
        return
    # FreeCAD finds its own panels' contents by looking inside the dock
    # (Tasks most of all: wrapped, no task panel could open - Appearance,
    # Material... did nothing). Only add-on panels with wide forms are wrapped.
    if dock.objectName() in FREECAD_PANELS or max(inner.minimumSizeHint().width(), inner.minimumWidth()) <= 160:
        return
    scroll = QtWidgets.QScrollArea()
    scroll.setObjectName("MUIDockScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setMinimumSize(0, 0)
    inner.setProperty("mui_wrapped", True)
    dock.setWidget(scroll)
    scroll.setWidget(inner)


def _pinOf(dock):
    """The helper attached to this dock. Matched on the dock itself, not on
    its name: FreeCAD names some panels only after creating them, so a helper
    made at creation carried an empty name and could never be found."""
    for o in mw.findChildren(ModernDock):
        if o.target is dock:
            return o
    return None


def _areaDocks(area):
    return [d for d in mw.findChildren(QtWidgets.QDockWidget)
            if managed(d) and d.isVisible() and not d.isFloating()
            and mw.dockWidgetArea(d) == area]


class TabHover(QtCore.QObject):
    """Tabbed docks that auto-hide: only the front tab's dock gets the mouse,
    so the others could never open. The tab bar (put along the edge of the
    strip) opens the side on hover and brings the hovered tab to the front."""

    def __init__(self):
        super().__init__(mw)
        self.setObjectName("MUITabHover")
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self.attach)
        self._timer.timeout.connect(attachNew)     # panels created later (Clipping...)
        self._timer.start(1000)
        self._closer = QtCore.QTimer(self)
        self._closer.setSingleShot(True)
        self._closer.timeout.connect(self.maybeCollapse)
        self.attach()

    def _sideOf(self, bar):
        titles = {bar.tabText(i).replace('&', '') for i in range(bar.count())}
        for d in mw.findChildren(QtWidgets.QDockWidget):
            if d.windowTitle().replace('&', '') in titles and managed(d):
                return mw.dockWidgetArea(d)
        return None

    def attach(self):
        for bar in mw.findChildren(QtWidgets.QTabBar):
            if bar.parent() is mw and not bar.property("mui_hover"):
                bar.setProperty("mui_hover", True)
                bar.setMouseTracking(True)
                bar.installEventFilter(self)

    def eventFilter(self, bar, ev):
        t = ev.type()
        if t in (QtCore.QEvent.Type.Enter, QtCore.QEvent.Type.MouseMove,
                 QtCore.QEvent.Type.HoverMove):
            area = self._sideOf(bar)
            if area is not None and collapsible(area):
                self._closer.stop()
                pos = bar.mapFromGlobal(QtGui.QCursor.pos())
                i = bar.tabAt(pos)
                if i >= 0 and i != bar.currentIndex():
                    bar.setCurrentIndex(i)
                for d in _areaDocks(area):
                    p = _pinOf(d)
                    if p is not None and p.autoHide and d.minimumWidth() <= 24 and d.maximumWidth() <= 24:
                        p.openDock(d)
                self._area = area
        elif t == QtCore.QEvent.Type.Leave:
            self._closer.start(CLOSE_MS)
        return False

    def maybeCollapse(self):
        area = getattr(self, "_area", None)
        if area is None or not collapsible(area):
            return
        if QtWidgets.QApplication.mouseButtons() != QtCore.Qt.MouseButton.NoButton:
            self._closer.start(CLOSE_MS)        # mid-drag (resizing): wait
            return
        cur = QtGui.QCursor.pos()
        docks = _areaDocks(area)
        for w in docks + [b for b in mw.findChildren(QtWidgets.QTabBar) if b.parent() is mw]:
            r = QtCore.QRect(w.mapToGlobal(QtCore.QPoint(0, 0)), w.size())
            # the resize handle sits just outside the dock: count a margin
            if w.isVisible() and r.adjusted(-GRAB_MARGIN, -GRAB_MARGIN,
                                            GRAB_MARGIN, GRAB_MARGIN).contains(cur):
                self._closer.start(CLOSE_MS)    # still near: check again
                return
        for d in docks:
            p = _pinOf(d)
            if p is not None and p.autoHide:
                p.collapsedDock(d, area)


def attachNew():
    for dockWid in mw.findChildren(QtWidgets.QDockWidget):
        if managed(dockWid) and _pinOf(dockWid) is None:
            ModernDock(dockWid)


def managed(dock):
    """Docks the collapse helper may take over. FreeCAD's transparent overlay
    panels are FreeCAD's own: replacing their title bar and features broke
    the overlay (the Tree view came back floating after a restart)."""
    name = dock.objectName()
    title = dock.windowTitle().replace('&', '')
    if name == "Modern Menu" or title in ("Modern Menu", "Modern UI Remix"):
        return False
    skip = params.GetString("NoAutoHide", "Tree view").split("|")
    if name in skip or title in skip:
        return False
    if dock.parent() is not mw:          # inside an overlay panel
        return False
    return True


def run():
    # tabs of the right-hand docks along the strip's edge, readable when collapsed
    mw.setTabPosition(QtCore.Qt.RightDockWidgetArea, QtWidgets.QTabWidget.TabPosition.East)
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if not managed(dock): continue
        ModernDock(dock)
    if mw.findChild(QtCore.QObject, "MUITabHover") is None:
        TabHover()

    for dock in mw.findChildren(QtWidgets.QDockWidget):
        object = mw.findChildren(QtCore.QObject, dock.objectName()+"pin")
        if object: 
            pinned = params.GetString(object[0].objectName()+'status', 'False')
            if pinned == 'True': object[0].pin()
