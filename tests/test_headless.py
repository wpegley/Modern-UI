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
    def GetInt(self, k, default=0): return self.d.get(k, default)
    def GetUnsigned(self, k, default=0): return self.d.get(k, default)
    def SetString(self, k, v): self.d[k] = v
PARAMS = {}
def ParamGet(path):
    return PARAMS.setdefault(path.split(":", 1)[-1], Param())
# The user's real setup: FreeCAD Dark theme (a stylesheet) while the Qt
# palette stays light, and an accent colour of #00ABFF.
ParamGet("User parameter:BaseApp/Preferences/MainWindow").d["Theme"] = "FreeCAD Dark"
ParamGet("User parameter:BaseApp/Preferences/Themes").d["ThemeAccentColor1"] = 11272191

FreeCAD = types.ModuleType("FreeCAD")
FreeCAD.ParamGet = ParamGet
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
check(menu.ribbonMode() == "full", "opens with full panels (ribbon %dpx)" % menu._stack.height())
labels = [menu._searchModel.item(i).text() for i in range(menu._searchModel.rowCount())]
check("Align to view" in labels and "Hole" in labels, "search indexes menus and ribbon (%d commands)" % len(labels))
menu._search.setText("polar"); menu._runTyped()
check(fired[-1:] == ["Polar pattern"], "search Enter runs the command")

# ---- theme follows FreeCAD, not the (light) Qt palette -------------------
from menu import theme as T
check(app.palette().color(QtGui.QPalette.ColorRole.Window).lightness() > 128,
      "precondition: Qt palette is light, like FreeCAD Dark's")
tk = getattr(menu, "_themeTokens", None) or {}
check(tk.get("bar") == T.DARK["bar"], "FreeCAD Dark theme gives the dark ribbon")
check(tk.get("accent", "").upper() == "#00ABFF", "accent taken from FreeCAD (%s)" % tk.get("accent"))
def contrast(a, b):
    def L(c):
        c = QtGui.QColor(c); v = []
        for x in (c.redF(), c.greenF(), c.blueF()):
            v.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    l1, l2 = sorted((L(a), L(b)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)
vp = menu._combo.view().palette()
cr = contrast(vp.color(QtGui.QPalette.ColorRole.Text), vp.color(QtGui.QPalette.ColorRole.Base))
check(cr >= 7, "workspace list text readable (contrast %.1f:1)" % cr)
check(T.CURRENT is not None and "color: %s" % tk.get("text") in modeling._menu.styleSheet(),
      "panel menus carry their own colours")

os.makedirs(OUT, exist_ok=True)
mw.grab().save(os.path.join(OUT, "ribbon_full.png"))
menu._combo.showPopup(); app.processEvents()
menu._combo.view().window().grab().save(os.path.join(OUT, "workspace_list.png")); menu._combo.hidePopup()
modeling._menu.popup(QtCore.QPoint(0, 0)); app.processEvents()
modeling._menu.grab().save(os.path.join(OUT, "caption_menu.png")); modeling._menu.hide()

# ---- dragging the handle: full -> strip -> bar --------------------------
barH = menu._bar.sizeHint().height()
check(menu.minimumSizeHint().height() <= barH, "handle can shrink to the top bar (%dpx)" % barH)
def drag_to(h):
    mw.resizeDocks([dock], [h], QtCore.Qt.Vertical); app.processEvents(); app.processEvents()
    return menu.ribbonMode()
check(drag_to(barH + 140) == "full", "tall: full panels")
def fully_visible(w):
    view = menu._stack.currentWidget().viewport()
    return w.isVisible() and view.rect().contains(QtCore.QRect(w.mapTo(view, QtCore.QPoint(0, 0)), w.size()))
check(all(fully_visible(t) for s in tab.sections() for t in s._tiles), "full: every tile visible")
m = drag_to(barH + 40)
check(m == "strip", "short: compact icon strip (%s at %dpx)" % (m, menu.height()))
check(all(not s._caption.isVisible() for s in tab.sections()), "strip hides captions")
padbtn = [t for t in modeling._tiles if t.action().text() == "Pad"][0]
check(padbtn.toolButtonStyle() == QtCore.Qt.ToolButtonIconOnly, "strip tiles are icon-only")
def on_screen(w):
    """The tile's whole rectangle lies inside the visible ribbon."""
    view = menu._stack.currentWidget().viewport()
    r = QtCore.QRect(w.mapTo(view, QtCore.QPoint(0, 0)), w.size())
    return w.isVisible() and view.rect().contains(r)
seen = [t for s in tab.sections() for t in s._tiles]
check(all(on_screen(t) for t in seen),
      "every strip tile is actually visible (%d/%d)" % (sum(on_screen(t) for t in seen), len(seen)))
mw.grab().save(os.path.join(OUT, "ribbon_strip.png"))
m = drag_to(barH + 4)
check(m == "bar" and not menu._stack.isVisible(), "shortest: top bar only (%s)" % m)
check(drag_to(barH + 140) == "full" and menu._stack.isVisible(), "drag back: full again")
check(padbtn.toolButtonStyle() == QtCore.Qt.ToolButtonTextUnderIcon, "labels come back")

# ---- auto-hide ----------------------------------------------------------
menu.toggleCollapsed(); app.processEvents()
check(menu.isAutoHide(), "auto-hide on")
check(dock.maximumHeight() <= barH + 4, "dock folds to the top bar (%d)" % dock.maximumHeight())
check(PARAMS["BaseApp/ModernUI"].d.get("AutoHide") == "On", "auto-hide remembered")
menu.showPeek(); app.processEvents()
check(menu.isPeeking() and menu._stack.isVisible(), "hover slides the ribbon out")
mw.grab().save(os.path.join(OUT, "ribbon_autohide_bar.png"))
QtGui.QCursor.setPos(5000, 5000)
for _ in range(4): menu._checkPeek()
check(not menu.isPeeking(), "ribbon slides away when the mouse leaves")
menu.toggleCollapsed(); app.processEvents(); app.processEvents()
check(not menu.isAutoHide() and menu._stack.isVisible() and menu._stack.parentWidget() is not menu._peek,
      "pinning puts the ribbon back")
check(dock.maximumHeight() > 1000, "dock can grow again")

print("PySide", PySide6.__version__, "| failures:", len(fails))
sys.exit(1 if fails else 0)
