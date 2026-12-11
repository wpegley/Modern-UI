"""Headless test of Modern UI against PySide6 (FreeCAD 26.3's Python).

FreeCAD/FreeCADGui are stubbed with a real QMainWindow holding real menus and
toolbars; the addon code under test is imported unmodified.
Usage: python -I test_modernui.py <ModernUI dir> <out dir>
"""
import os, sys, types
os.environ["QT_QPA_PLATFORM"] = "offscreen"
MUI, OUT = sys.argv[1], sys.argv[2]

import PySide6
from PySide6 import QtCore, QtGui, QtWidgets
shim = types.ModuleType("PySide")
shim.QtCore, shim.QtGui, shim.QtWidgets = QtCore, QtGui, QtWidgets
sys.modules["PySide"] = shim

app = QtWidgets.QApplication([])
mw = QtWidgets.QMainWindow()
mw.resize(1500, 800)
mw.setCentralWidget(QtWidgets.QLabel("3D view"))

class Sig(QtCore.QObject):
    workbenchActivated = QtCore.Signal(str)
sig = Sig()
mw.workbenchActivated = sig.workbenchActivated

fired = []
def mkaction(text, tip=""):
    icon = app.style().standardIcon(QtWidgets.QStyle.StandardPixmap(len(fired) % 60 + 1))
    a = QtGui.QAction(icon, text, mw)
    a.setStatusTip(tip or ("Run " + text))
    a.triggered.connect(lambda _=False, t=text: fired.append(t))
    fired.append(None); fired.pop()
    return a

WB = {
    "PartDesignWorkbench": ("Part Design", {
        "Part Design Helper": ["Create body", "Create sketch", "Validate sketch", "Check geometry"],
        "Part Design Modeling": ["Pad", "Revolution", "Additive loft", "Additive pipe", "Additive helix",
                                 "Pocket", "Hole", "Groove", "Subtractive loft", "Subtractive pipe",
                                 "Subtractive helix", "Fillet", "Chamfer", "Draft", "Thickness",
                                 "Mirrored", "Linear pattern", "Polar pattern", "MultiTransform"],
        "View": ["Fit all"], "Workbench": ["(selector)"],
    }),
    "StructureToolsWorkbench": ("Structure Tools", {
        "Model": ["Member", "Support", "Section", "Material", "Load"],
        "Analysis": ["Calculate", "Diagram", "Report"],
    }),
}
toolbars = {}
for key, (title, tbs) in WB.items():
    for tbname, cmds in tbs.items():
        tb = QtWidgets.QToolBar(tbname); tb.setObjectName(tbname)
        for i, c in enumerate(cmds):
            tb.addAction(mkaction(c))
            if i == 3: tb.addSeparator()
        mw.addToolBar(tb); toolbars[tbname] = tb
m = mw.menuBar().addMenu("&Edit"); m.addAction(mkaction("Undo")); sub = m.addMenu("Placement"); sub.addAction(mkaction("Align to view"))

class Workbench:
    """Mimics FreeCAD: name() forwards to __Workbench__, which FreeCAD only
    attaches after the workbench is initialised. Before that it raises."""
    def __init__(self, key): self.key = key; self.MenuText = WB[key][0]; self.Icon = ""
    def name(self): return self.__Workbench__.name()
    def _initialise(self):
        key = self.key
        self.__Workbench__ = type("Core", (), {"name": lambda s: key})()
    def listToolbars(self): return list(WB[self.key][1])
    def listMenus(self): return ["&Edit"]
wbs = {k: Workbench(k) for k in WB}
state = {"active": "PartDesignWorkbench"}

class Param:
    def __init__(self): self.d = {}
    def GetString(self, k, default=""): return self.d.get(k, default)
    def GetInt(self, k, default=0): return default
    def SetString(self, k, v): self.d[k] = v

FreeCAD = types.ModuleType("FreeCAD")
FreeCAD.ParamGet = lambda path: Param()
FreeCAD.openDocument = lambda p: None
FreeCADGui = types.ModuleType("FreeCADGui")
FreeCADGui.getMainWindow = lambda: mw
FreeCADGui.listWorkbenches = lambda: dict(wbs)
FreeCADGui.activeWorkbench = lambda: wbs[state["active"]]
def activate(k):
    state["active"] = k; wbs[k]._initialise(); sig.workbenchActivated.emit(k)
FreeCADGui.activateWorkbench = activate
sys.modules["FreeCAD"], sys.modules["FreeCADGui"] = FreeCAD, FreeCADGui

sys.path.insert(0, MUI)
import FCBinding

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

# Start-up as seen in FreeCAD 26.3: the active workbench is not initialised
# yet when Modern UI builds, so name() raises; it initialises a moment later.
FCBinding.run("PartDesignWorkbench")
dock = mw.findChild(QtWidgets.QDockWidget, "Modern Menu")
check(dock is not None, "ribbon dock created while workbench uninitialised")
menu = dock.widget()
mw.show(); app.processEvents()
check(menu.currentTab().sections() == [], "no panels before the workbench initialises")
QtCore.QTimer.singleShot(150, wbs["PartDesignWorkbench"]._initialise)
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(600, loop.quit); loop.exec()

check(menu._combo.count() == 2, "workspace dropdown lists both workbenches")
check(menu.currentTitle() == "Part Design", "dropdown follows the active workbench")
tab = menu.currentTab()
titles = [s.title() for s in tab.sections()]
check(titles == ["Helper", "Modeling"], "panels built from toolbars, chrome toolbars skipped: %s" % titles)
modeling = tab.sections()[1]
check(len(modeling.actions_()) == 19, "every command in the caption menu")
check(modeling.overflowCount() > 0, "overflow commands kept out of the tiles (%d)" % modeling.overflowCount())
check(all(not tb.isVisible() for tb in toolbars.values()), "FreeCAD toolbars hidden")

# tile click triggers the real FreeCAD action, label is not renamed
btns = modeling.findChildren(FCBinding.QtWidgets.QToolButton)
pad = [b for b in btns if getattr(b, "action", None) and callable(b.action) and b.action() and b.action().text() == "Pad"][0]
pad.click()
check(fired[-1:] == ["Pad"], "tile click triggers the command")
check(pad.action().text() == "Pad", "command text untouched")

# switch via dropdown
menu._combo.setCurrentIndex(menu.indexOf("Structure Tools")); app.processEvents()
check(state["active"] == "StructureToolsWorkbench", "dropdown activates the workbench")
check([s.title() for s in menu.currentTab().sections()] == ["Model", "Analysis"], "second workspace panels built")

# switch from outside (Python console)
FreeCADGui.activateWorkbench("PartDesignWorkbench"); app.processEvents()
check(menu.currentTitle() == "Part Design", "dropdown follows outside switch")
check(len(tab.sections()) == 2, "panels not duplicated on revisit")

# search
labels = [menu._searchModel.item(i).text() for i in range(menu._searchModel.rowCount())]
check("Align to view" in labels and "Hole" in labels, "search indexes menus and ribbon (%d commands)" % len(labels))
menu._search.setText("polar"); menu._runTyped()
check(fired[-1:] == ["Polar pattern"], "search Enter runs the command")

# collapse
menu.toggleCollapsed(); app.processEvents()
check(not menu._stack.isVisible(), "ribbon collapses")
menu.toggleCollapsed(); app.processEvents()

os.makedirs(OUT, exist_ok=True)
mw.grab().save(os.path.join(OUT, "ribbon_light.png"))
pal = QtGui.QPalette(QtGui.QColor("#2b2b2b"))
app.setPalette(pal); app.processEvents(); menu.applyTheme(); app.processEvents()
mw.grab().save(os.path.join(OUT, "ribbon_dark.png"))
modeling._menu.popup(QtCore.QPoint(0, 0)); app.processEvents()
modeling._menu.grab().save(os.path.join(OUT, "caption_menu.png")); modeling._menu.hide()

print("PySide", PySide6.__version__, "| failures:", len(fails))
sys.exit(1 if fails else 0)
