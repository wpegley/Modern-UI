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

import FreeCAD, FreeCADGui
from menu.ModernMenu import QModernMenu
from menu.FileMenu import QFileMenu, QFileMenuPanel
from menu.RecentFilesManager import QRecentFilesManager
from PySide import QtCore, QtGui, QtWidgets
from Preferences import Preferences
from dock import ModernDock
import webbrowser
import os

mw = FreeCADGui.getMainWindow()
p = FreeCAD.ParamGet("User parameter:BaseApp/ModernUI")
path = os.path.dirname(__file__) + "/Resources/icons/"

def activeKey():
    """Registry key of the active workbench, e.g. 'PartDesignWorkbench'.

    Workbench.name() is unsafe here: on a Python workbench it forwards to
    __Workbench__, which FreeCAD only attaches once the workbench is fully
    initialised, so it raises AttributeError during start-up. Look the
    instance up in the registry instead.
    """
    wb = FreeCADGui.activeWorkbench()
    if wb is None:
        return None
    for key, inst in FreeCADGui.listWorkbenches().items():
        if inst is wb:
            return key
    try:
        return wb.name()
    except Exception:
        return type(wb).__name__


class MenuDock(QtWidgets.QDockWidget):
    """
    Create QDockWidget for ModernMenu.
    """

    SIDE = (QtCore.Qt.LeftDockWidgetArea, QtCore.Qt.RightDockWidgetArea)
    TREE_DOCKS = ("Combo View", "Tree view", "Model")

    def __init__(self):
        super(MenuDock, self).__init__(mw, QtCore.Qt.FramelessWindowHint)
        self.setObjectName("Modern Menu")
        self.setWindowTitle("Modern UI Remix")   # objectName stays "Modern Menu" (saved layouts)
        self.setFeatures(QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
                         | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        self.setAllowedAreas(QtCore.Qt.AllDockWidgetAreas)
        self._grip = DockGrip(self)
        self.setTitleBarWidget(self._grip)
        menu = ModernMenu()
        self.setWidget(menu)
        self.setMinimumHeight(0)
        menu.dockRequested.connect(self.moveTo)
        self.dockLocationChanged.connect(self._areaChanged)
        self.topLevelChanged.connect(self._floatingChanged)
        self._applyOrientation(QtCore.Qt.TopDockWidgetArea)

    # -- where the ribbon lives ------------------------------------------
    def _applyOrientation(self, area):
        vertical = area in self.SIDE
        if self.isFloating():
            vertical = self.height() > self.width()
        # grip runs along the short side: left edge at the top, top edge at a side
        f = self.features()
        vt = QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetVerticalTitleBar
        self.setFeatures(f & ~vt if vertical else f | vt)
        self._grip.setVertical(not vertical)
        self.widget().setVertical(vertical)

    def _areaChanged(self, area):
        self._applyOrientation(area)
        name = {QtCore.Qt.LeftDockWidgetArea: "left", QtCore.Qt.RightDockWidgetArea: "right",
                QtCore.Qt.BottomDockWidgetArea: "bottom"}.get(area, "top")
        p.SetString("DockArea", name)

    def _floatingChanged(self, floating):
        if floating:
            self._applyOrientation(None)
            p.SetString("DockArea", "float")

    def _treeDock(self):
        for name in self.TREE_DOCKS:
            d = mw.findChild(QtWidgets.QDockWidget, name)
            if d is not None and d is not self and not d.isFloating() and d.isVisible():
                return d
        return None

    def moveTo(self, where):
        """'top', 'left' (beside the tree view), 'right' or 'float'."""
        menu = self.widget()
        if where == "float":
            self.setFloating(True)
            self.resize(VERTICAL_FLOAT)
            self._applyOrientation(None)
            p.SetString("DockArea", "float")
            return
        self.setFloating(False)
        if where == "left":
            tree = self._treeDock()
            if tree is not None and mw.dockWidgetArea(tree) == QtCore.Qt.LeftDockWidgetArea:
                mw.splitDockWidget(tree, self, QtCore.Qt.Horizontal)
            else:
                mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, self)
            area = QtCore.Qt.LeftDockWidgetArea
        elif where == "right":
            mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, self)
            area = QtCore.Qt.RightDockWidgetArea
        else:
            mw.addDockWidget(QtCore.Qt.TopDockWidgetArea, self)
            area = QtCore.Qt.TopDockWidgetArea
        self._areaChanged(area)
        # size it once the main window has re-laid out its dock areas,
        # otherwise the new split gets the minimum width
        def size():
            if area in self.SIDE:
                mw.resizeDocks([self], [menu.sizeHint().width()], QtCore.Qt.Horizontal)
            else:
                mw.resizeDocks([self], [menu.sizeHint().height()], QtCore.Qt.Vertical)
        size()
        QtCore.QTimer.singleShot(0, size)


VERTICAL_FLOAT = QtCore.QSize(280, 640)


class DockGrip(QtWidgets.QWidget):
    """Thin dotted handle to drag the ribbon to another dock position.

    It replaces the dock's title bar; Qt starts the drag from it because
    the grip ignores mouse presses.
    """

    def __init__(self, dock):
        super().__init__(dock)
        self._vertical = True
        self.setCursor(QtCore.Qt.SizeAllCursor)
        self.setToolTip("Drag to move the ribbon (top, beside the tree view, right, or float)")

    def setVertical(self, vertical):
        self._vertical = vertical
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        return QtCore.QSize(8, 8)

    def minimumSizeHint(self):
        return QtCore.QSize(8, 8)

    def paintEvent(self, ev):
        from menu import theme
        t = theme.CURRENT or theme.LIGHT
        qp = QtGui.QPainter(self)
        qp.fillRect(self.rect(), QtGui.QColor(t["bar"]))
        qp.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        qp.setPen(QtCore.Qt.NoPen)
        qp.setBrush(QtGui.QColor(t["caption"]))
        r = self.rect()
        for i in range(-2, 3):
            if self._vertical:
                c = QtCore.QPointF(r.center().x() + 0.5, r.center().y() + i * 5)
            else:
                c = QtCore.QPointF(r.center().x() + i * 5, r.center().y() + 0.5)
            qp.drawEllipse(c, 1.2, 1.2)


class ModernMenu(QModernMenu):
    """
    Create ModernMenu QWidget.
    """
    actions = {}
    Enabled = {}

    def __init__(self):
        """
        Constructor
        """
        icon = QtGui.QIcon(path + 'ModernUI.svg')
        super(ModernMenu, self).__init__(icon, 'Modern UI Remix')
        self.actions = {}
        self.Enabled = {}
        self.createModernMenu()
        self.workspaceChanged.connect(self.selectWorkbench)
        # Follow workbench switches made elsewhere (Python, other addons)
        mw.workbenchActivated.connect(self._onWorkbenchActivated)
        self._syncToActive()
        self.selectWorkbench()

    def createModernMenu(self):
        """
        Create menu tabs.
        """
        enabledList,positionList = self.getParameters()
        WBList = FreeCADGui.listWorkbenches()
        for position in positionList:
            try:
                if position in enabledList:
                    Icon = self.getWorkbenchIcon(WBList[position].Icon)
                    Name = WBList[position].MenuText
                    self.actions[Name] = position
                    self.Enabled[Name] = False
                    self.addTab(Icon, Name)
            except Exception:
                pass

    def createFileMenu(self):
        """
        Add file, macro toolbars and settings to file menu and add recent files.
        """
        workbench = FreeCADGui.activeWorkbench()
        if not hasattr(workbench,'__Workbench__'): return
        menu_list = workbench.listMenus()
        fileMenu = QFileMenu()
        menuBar = mw.menuBar()
        for action in menuBar.actions():
            if action.data() not in menu_list:continue
            if action.isSeparator():
                fileMenu.addSeparator()

            else:
                panel = QFileMenuPanel(action.text().replace('&', ''))
                fileMenu.addArrowButton(panel, icon=action.icon(), title=action.text())

                for action in action.menu().actions():
                    if action.isSeparator():
                        panel.addSeparator()

                    else:
                        btn = panel.addButton()
                        btn.setDefaultAction(action)

        # Add settings to file menu
        fileMenu.addSeparator()
        fileMenu.addButton(
            icon= path+'Patreon', title='Support Developer',handler=self.open_donation, 
            statusTip='Support Hakan Seven to see more update on ModernUI')

        # Add settings to file menu
        fileMenu.addSeparator()
        fileMenu.addButton(
            icon= path+'Settings', title='Modern Settings',handler=Preferences, 
            statusTip='Set Modern UI Remix preferences')

        # Add recent files
        fileMenu.recentFileClicked.connect(self.openFile)
        fileList = self.getRecentFiles()
        fileList.reverse()
        RFManager = QRecentFilesManager()
        for file in fileList:
            RFManager.addPath(file)
        fileMenu.setRecentFilesManager(RFManager)
        self.setFileMenu(fileMenu)

    def open_donation(self):
        webbrowser.open('https://www.patreon.com/HakanSeven12')

    # Toolbars that stay out of the ribbon (FreeCAD chrome, not commands)
    SKIP_TOOLBARS = ('Workbench', 'View', 'Macro')
    # FreeCAD-wide toolbars whose commands live on keyboard shortcuts (and
    # in the File button / search): left out of the ribbon by default
    KEYBOARD_TOOLBARS = ('File', 'Edit', 'Clipboard', 'Navigation', 'Help')
    # "Create part / group" joins the workbench's first panel, so it sits
    # beside "Create body" etc. where a model starts
    START_TOOLBARS = ('Structure',)
    # standard views: a small panel at the very end
    LAST_TOOLBARS = ('Individual views',)

    def _addToolbar(self, section, toolbar, large=None):
        """Copy one FreeCAD toolbar's commands into a ribbon panel."""
        TB = mw.findChildren(QtWidgets.QToolBar, toolbar)
        if not TB: return
        for action in TB[0].actions():
            if action.isSeparator():
                if section.actions_(): section.addSeparator()
                continue
            if not action.text() or isinstance(action, QtWidgets.QWidgetAction):
                continue
            # a command already shown in an earlier panel is not repeated
            key = action.objectName() or action.text().replace("&", "")
            if key in self._seen:
                continue
            self._seen.add(key)
            btn = TB[0].widgetForAction(action)
            menu = btn.menu() if isinstance(btn, QtWidgets.QToolButton) else None
            section.addAction(action, menu=menu, large=False if large is False else None)
    KEEP_VISIBLE = ("draft_status_scale_widget", "draft_snap_widget")

    def _syncToActive(self):
        """Point the workspace dropdown at FreeCAD's active workbench."""
        wb = FreeCADGui.activeWorkbench()
        if wb is None:
            return False
        active = activeKey()
        for title, key in self.actions.items():
            if key == active:
                self.setCurrentIndex(self.indexOf(title), emit=False)
                return True
        return False

    def _onWorkbenchActivated(self, name):
        for title, key in self.actions.items():
            if key == name:
                if self.currentTitle() != title:
                    self.setCurrentIndex(self.indexOf(title), emit=False)
                self.selectWorkbench(activate=False)
                return

    def selectWorkbench(self, index=None, activate=True):
        """Activate the chosen workbench and move its toolbars into the ribbon."""
        tabName = self.currentTitle().replace('&', '')
        tab = self.currentTab()
        if tab is None or tabName not in self.actions:
            return

        if activate and activeKey() != self.actions[tabName]:
            # workbenchActivated fires and calls us again with activate=False
            FreeCADGui.activateWorkbench(self.actions[tabName])
            return
        workbench = FreeCADGui.activeWorkbench()

        self.createFileMenu()
        for tbb in mw.findChildren(QtWidgets.QToolBar):
            if tbb.objectName() in self.KEEP_VISIBLE: continue
            tbb.hide()

        self._refreshSearch(workbench)
        if self.Enabled.get(tabName): return
        if not hasattr(workbench, '__Workbench__'):
            # Still initialising (start-up): its toolbars don't exist yet.
            # Retry shortly instead of leaving the ribbon empty.
            self._retries = getattr(self, '_retries', 0) + 1
            if self._retries <= 50:
                QtCore.QTimer.singleShot(100, lambda: self.selectWorkbench(activate=False))
            return
        self._retries = 0

        NOR = {"3": 3, "4": 4}.get(p.GetString("NumberOfRows", "3"), 5)
        names = [n for n in workbench.listToolbars() if n not in self.SKIP_TOOLBARS]

        self._seen = set()
        showKeys = p.GetBool("ShowKeyboardToolbars", False)
        start = [n for n in self.START_TOOLBARS if n in names]
        last = [n for n in self.LAST_TOOLBARS if n in names]
        keys = [n for n in self.KEYBOARD_TOOLBARS if n in names]
        own = [n for n in names if n not in start + last + keys]

        first = True
        for toolbar in own:
            title = toolbar.replace(tabName + " ", "")
            section = tab.addSection(title, NOR)
            if first and start:
                # Create part / group first, then the workbench's own starters
                for name in start:
                    self._addToolbar(section, name)
                    section.addSeparator()
            self._addToolbar(section, toolbar)
            if not section.actions_():
                tab.removeSection(section)
            else:
                first = False
        if first and start:          # workbench with no toolbars of its own
            last = start + last
        for title, group in (("Views", last), ("General", keys if showKeys else [])):
            if not group: continue
            section = tab.addSection(title, NOR, maxCols=12)
            for i, name in enumerate(group):
                if i: section.addSeparator()
                self._addToolbar(section, name, large=False)
            if not section.actions_():
                tab.removeSection(section)
        self.Enabled[tabName] = True

    def _refreshSearch(self, workbench):
        """Index every command FreeCAD knows about for the search box."""
        found = []
        def walk(menu, prefix):
            for a in menu.actions():
                if a.isSeparator(): continue
                label = a.text().replace('&', '')
                if a.menu() is not None:
                    walk(a.menu(), prefix + label + " › ")
                elif label:
                    found.append((label, a))
        for top in mw.menuBar().actions():
            if top.menu() is not None:
                walk(top.menu(), "")
        for tb in mw.findChildren(QtWidgets.QToolBar):
            for a in tb.actions():
                label = a.text().replace('&', '')
                if label and not a.isSeparator() and a.menu() is None:
                    found.append((label, a))
        self.setSearchActions(found)
    def getParameters(self):
        """
        Get saved parameters.
        """
        workbench_list = [*FreeCADGui.listWorkbenches()]
        workbenches = ",".join(workbench_list)
        enabled = p.GetString("Enabled", workbenches)
        partially = p.GetString("Partially")
        unchecked = p.GetString("Unchecked")
        position = p.GetString("Position", workbenches)

        enabled = enabled.split(",")
        partially = partially.split(",")
        unchecked = unchecked.split(",")
        position = position.split(",")

        for i in workbench_list:
            if i not in enabled and i not in partially and i not in unchecked: 
                enabled.append(i)

                if i not in position:
                    position.append(i)

        return enabled, position

    def getWorkbenchIcon(self, icon):
        """
        Return workbench icon
        """
        if str(icon.find("XPM")) != "-1":
            Icon = []
            for a in ((((icon
                        .split('{', 1)[1])
                        .rsplit('}', 1)[0])
                    .strip())
                    .split("\n")):
                Icon.append((a
                            .split('"', 1)[1])
                            .rsplit('"', 1)[0])
            Icon = QtGui.QIcon(QtGui.QPixmap(Icon))
        else:
            Icon = QtGui.QIcon(QtGui.QPixmap(icon))
        if Icon.isNull():
            Icon = QtGui.QIcon(":/icons/freecad")
        return Icon

    def getRecentFiles(self):
        """
        Return recent files list.
        """
        fileList = []
        rf = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/RecentFiles")
        rfcount = rf.GetInt("RecentFiles",0)
        for i in range(rfcount):
            filename = rf.GetString("MRU%d" % (i))
            fileList.append(filename)
        return fileList

    def openFile(self, path):
        """
        Open given file in FreeCAD.
        """
        try:
            FreeCAD.openDocument(path)
        except Exception:
            print('File not found')




    
class run:
    """
    Activate Modern UI.
    """
    def __init__(self, name):
        """
        Constructor
        """
        disable = 0
        if name != "NoneWorkbench":
            # Disable connection after activation
            mw = FreeCADGui.getMainWindow()
            try:
                mw.workbenchActivated.disconnect(run)
            except (RuntimeError, TypeError):
                pass
            if disable: return
            dock = MenuDock()
            mw.addDockWidget(QtCore.Qt.TopDockWidgetArea, dock)
            # put it back where the user left it
            where = p.GetString("DockArea", "top")
            if where in ("left", "right", "float"):
                QtCore.QTimer.singleShot(0, lambda: dock.moveTo(where))
            CollapsDock = p.GetString("CollapsibleDock", "On")
            if CollapsDock == "On": ModernDock.run()
            watchClipping(mw)
            # the saved default layout goes on last, once the docks exist
            # FreeCAD shows (and may maximize) the window after the modules
            # load, so wait until it's on screen and settled, then restore
            restoreWhenShown(mw)


LAYOUT = "User parameter:BaseApp/ModernUI/Layout"


def _pinObjects(mw):
    return [o for o in mw.findChildren(QtCore.QObject)
            if o.objectName().endswith("pin") and hasattr(o, "autoHide") and getattr(o, "target", None)]


def saveLayout(mw=None):
    """Remember the window (size, position, monitor), every dock's place and
    width, and which docks are pinned open, as the layout to start with."""
    mw = mw or FreeCADGui.getMainWindow()
    lp = FreeCAD.ParamGet(LAYOUT)
    lp.SetString("Geometry", bytes(mw.saveGeometry().toHex()).decode())
    lp.SetString("State", bytes(mw.saveState().toHex()).decode())
    pinned = [o.objectName() for o in _pinObjects(mw)
              if o.autoHide == 0 and mw.dockWidgetArea(o.target) != QtCore.Qt.NoDockWidgetArea]
    lp.SetString("PinnedOpen", "|".join(pinned))
    widths = ["%s=%d" % (o.objectName(), o.orgWidth) for o in _pinObjects(mw) if o.orgWidth > 40]
    lp.SetString("OpenWidths", "|".join(widths))
    FreeCAD.Console.PrintMessage("Modern UI Remix: layout saved as the default.\n")


def restoreWhenShown(mw, tries=[0]):
    """Restore once the window has been visible for a moment (up to ~30 s)."""
    if mw.isVisible() and tries[0] >= 0:
        tries[0] = -1
        QtCore.QTimer.singleShot(1200, lambda: restoreLayout(mw))
        return
    tries[0] += 1
    if 0 <= tries[0] < 60:
        QtCore.QTimer.singleShot(500, lambda: restoreWhenShown(mw))


def restoreLayout(mw=None):
    mw = mw or FreeCADGui.getMainWindow()
    lp = FreeCAD.ParamGet(LAYOUT)
    geo, state = lp.GetString("Geometry", ""), lp.GetString("State", "")
    if not geo and not state:
        return False
    try:
        if geo: mw.restoreGeometry(QtCore.QByteArray.fromHex(geo.encode()))
        # Dock places are FreeCAD's own job (its saved state knows overlay
        # panels; Qt's restoreState doesn't and pulled the transparent Tree
        # view back into a side dock). Only the ribbon's place is ours.
        pins = {o.objectName(): o for o in _pinObjects(mw)}
        for item in filter(None, lp.GetString("OpenWidths", "").split("|")):
            name, _, w = item.rpartition("=")
            if name in pins: pins[name].orgWidth = int(w)
        for name in filter(None, lp.GetString("PinnedOpen", "").split("|")):
            o = pins.get(name)
            if o is not None and o.autoHide == 1:
                o.pin()                   # same as clicking its pin
        return True
    except Exception as e:
        FreeCAD.Console.PrintWarning("Modern UI Remix: could not restore the layout: %s\n" % e)
        return False


def _flatten(layout, out):
    """Widgets of a layout in reading order (grid: row by row), descending
    into nested layouts; spacers dropped."""
    items = []
    if isinstance(layout, QtWidgets.QGridLayout):
        cells = []
        for i in range(layout.count()):
            r, c, _rs, _cs = layout.getItemPosition(i)
            cells.append((r, c, layout.itemAt(i)))
        items = [it for _r, _c, it in sorted(cells, key=lambda x: (x[0], x[1]))]
    else:
        items = [layout.itemAt(i) for i in range(layout.count())]
    for it in items:
        if it.widget() is not None:
            out.append(it.widget())
        elif it.layout() is not None:
            _flatten(it.layout(), out)
    return out


def _empty(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.layout() is not None:
            _empty(it.layout())


def stackVertically(root):
    """Re-lay a form top to bottom: every box's label, field and button one
    under the other, so it reads in a narrow side panel. The same widgets
    are kept (only moved), so they still drive FreeCAD as before."""
    if root is None or root.property("mui_stacked"):
        return False
    boxes = [root] + root.findChildren(QtWidgets.QWidget)
    for w in boxes:
        lay = w.layout()
        if lay is None or (isinstance(lay, QtWidgets.QVBoxLayout) and
                           all(lay.itemAt(i).layout() is None for i in range(lay.count()))):
            continue
        widgets = _flatten(lay, [])
        if not widgets:
            continue
        m = lay.contentsMargins()
        _empty(lay)                                 # detach, keep the widgets
        QtWidgets.QWidget().setLayout(lay)          # retire the (empty) layout
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(m.left(), m.top(), m.right(), m.bottom())
        v.setSpacing(4)
        for x in widgets:
            if isinstance(x, (QtWidgets.QAbstractSpinBox, QtWidgets.QLineEdit, QtWidgets.QComboBox)):
                x.setMinimumWidth(0)
                x.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                                x.sizePolicy().verticalPolicy())
            v.addWidget(x)
        v.addStretch(0) if w is root else None
    root.setProperty("mui_stacked", True)
    return True


def stackClipping(mw):
    """Find FreeCAD's Clipping panel and stack it (once)."""
    if not p.GetBool("ClippingVertical", True):
        return
    for d in mw.findChildren(QtWidgets.QDockWidget):
        if "clip" not in (d.objectName() + d.windowTitle()).lower():
            continue
        inner = d.widget()
        if isinstance(inner, QtWidgets.QScrollArea):     # Modern UI's narrow wrap
            inner = inner.widget()
        try:
            stackVertically(inner)
        except Exception as e:
            FreeCAD.Console.PrintWarning("Modern UI Remix: could not stack Clipping: %s\n" % e)


def _clippingOpen(mw):
    return any(d.isVisible() and "clip" in (d.objectName() + d.windowTitle()).lower()
               for d in mw.findChildren(QtWidgets.QDockWidget))


def watchClipping(mw):
    """Preference "Open Clipping with each 3D view": Clipping needs a 3D view,
    so it opens when one becomes active rather than at start-up."""
    area = mw.findChild(QtWidgets.QMdiArea)
    if area is None:
        return
    def onView(win):
        if win is None or not p.GetBool("ClippingAtStartup", False):
            return
        if "View3DInventor" not in type(win.widget()).__name__ and \
                not hasattr(FreeCADGui.activeView(), "getCameraNode"):
            return
        if _clippingOpen(mw):
            return
        try:
            FreeCADGui.runCommand("Std_ToggleClipPlane")
            # FreeCAD opens it on the left; it belongs on the right with
            # Report, Selection and Python console
            for d in mw.findChildren(QtWidgets.QDockWidget):
                if "clip" in (d.objectName() + d.windowTitle()).lower() and \
                        not d.isFloating() and \
                        mw.dockWidgetArea(d) != QtCore.Qt.RightDockWidgetArea:
                    mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, d)
                    d.show()
        except Exception as e:
            FreeCAD.Console.PrintWarning("Modern UI Remix: could not open Clipping: %s\n" % e)
    area.subWindowActivated.connect(lambda w: QtCore.QTimer.singleShot(0, lambda: onView(w)))
    # Clipping may also be opened by hand (View > Clipping plane): stack it
    # whenever it shows up
    sweep = QtCore.QTimer(mw)
    sweep.setObjectName("MUIClippingSweep")
    sweep.timeout.connect(lambda: stackClipping(mw))
    sweep.start(1000)
    watchTasks(mw)


def watchTasks(mw):
    """When a task panel opens (ShowRoom Appearance, a sketch, a pad...),
    bring the Tasks tab forward: it shares a tab group with Modern Menu,
    so the panel opened out of sight and the command seemed to do nothing."""
    state = {"open": False}

    def check():
        try:
            busy = bool(FreeCADGui.Control.activeDialog())
        except Exception:
            return
        if busy and not state["open"] and p.GetBool("RaiseTasks", True):
            d = mw.findChild(QtWidgets.QDockWidget, "Tasks") or \
                mw.findChild(QtWidgets.QDockWidget, "Combo View")
            if d is not None:
                d.show()
                d.raise_()
        elif state["open"] and not busy:
            QtCore.QTimer.singleShot(0, backToMenu)     # task done: ribbon again
        state["open"] = busy

    def backToMenu():
        try:
            if FreeCADGui.Control.activeDialog():
                return
        except Exception:
            return
        m = mw.findChild(QtWidgets.QDockWidget, "Modern Menu")
        if m is not None and m.isVisible():
            m.raise_()

    # switching workbench rebuilds the ribbon and Qt brings another tab
    # forward: put Modern Menu back on top (once the switch has settled)
    mw.workbenchActivated.connect(lambda _n: QtCore.QTimer.singleShot(300, backToMenu))

    t = QtCore.QTimer(mw)
    t.setObjectName("MUITaskWatch")
    t.timeout.connect(check)
    t.start(250)
