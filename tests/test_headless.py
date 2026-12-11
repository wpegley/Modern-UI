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
tree = QtWidgets.QDockWidget("Combo View", mw); tree.setObjectName("Combo View")
combi = QtWidgets.QTabWidget(); combi.setObjectName("combiTab"); combi.addTab(QtWidgets.QTreeWidget(), "Model")
tree.setWidget(combi); mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, tree)

class Sig(QtCore.QObject):
    workbenchActivated = QtCore.Signal(str)
    mainWindowClosed = QtCore.Signal()
sig = Sig()
mw.workbenchActivated = sig.workbenchActivated
mw.mainWindowClosed = sig.mainWindowClosed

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
        "File": ["New", "Open", "Save"], "Edit": ["Undo", "Redo"],
        "Clipboard": ["Cut", "Copy", "Paste"],
        "Individual views": ["Isometric", "Front", "Top", "Right"],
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
            if i in (3, 8, 13): tb.addSeparator()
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
check(titles == ["General", "Helper", "Modeling"], "File/Edit/Clipboard/views merged into General: %s" % titles)
general = tab.sections()[0]
gtexts = [a.text() for a in general.actions_()]
check(all(x in gtexts for x in ("Save", "Undo", "Paste", "Isometric")), "General holds all four toolbars (%d commands)" % len(gtexts))
check(all(not t.isLarge() for t in general._tiles), "General uses small icons only")
check(general.overflowCount() == 0, "General shows every command")
modeling = tab.sections()[2]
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
check(len(tab.sections()) == 3, "panels not duplicated on revisit")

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

# ---- dock beside the tree view (wide screens: trade width for height) ---
def settle():
    for _ in range(4): app.processEvents()
check(dock.titleBarWidget() is not None and dock.titleBarWidget().width() > 0
      and bool(dock.features() & QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable),
      "ribbon has a drag grip and can be moved")
menu.dockRequested.emit("left"); settle()
check(mw.dockWidgetArea(dock) == QtCore.Qt.LeftDockWidgetArea, "position menu docks it on the left")
tg, dg = tree.geometry(), dock.geometry()
check(dg.left() >= tg.right() - 2 and dg.top() < tg.bottom() and tg.top() < dg.bottom(),
      "sits beside the tree view, not under it (tree %s, ribbon %s)" % (tg.getRect(), dg.getRect()))
check(menu.isVertical() and tab.mode() == "vertical", "switches to the vertical layout")
check(dock.width() >= 240, "opens at its preferred width, not the minimum (%dpx)" % dock.width())
def within_bar(w):
    r = QtCore.QRect(w.mapTo(menu, QtCore.QPoint(0, 0)), w.size())
    return w.isVisible() and r.right() <= menu.width() and r.left() >= 0
check(within_bar(menu._combo) and within_bar(menu._search),
      "workspace and search fit the side panel (combo %s, panel %d)" % (menu._combo.geometry().getRect(), menu.width()))
check(menu._appBtn.width() >= menu._appBtn.sizeHint().width(), "File button not squeezed")
check(PARAMS["BaseApp/ModernUI"].d.get("DockArea") == "left", "position remembered")
pinobj = mw.findChildren(QtCore.QObject, "Combo Viewpin")
try:
    pinobj[0].pin(); pinobj[0].pin(); settle(); ok = True
except Exception as e:
    ok = False; print("   pin error:", type(e).__name__, e)
check(bool(pinobj) and ok, "pinning the tree view with the ribbon beside it works")
check(not menu._minBtn.isVisible(), "auto-hide button hidden when docked at the side")
view = menu._stack.currentWidget().viewport()
def inside_width(w):
    r = QtCore.QRect(w.mapTo(view, QtCore.QPoint(0, 0)), w.size())
    return w.isVisible() and r.left() >= 0 and r.right() <= view.width()
vt = [t for s in tab.sections() for t in s.flyTiles()]
check(all(inside_width(t) for t in vt), "icons wrap inside the side panel (%d/%d, panel %dpx)"
      % (sum(inside_width(t) for t in vt), len(vt), view.width()))
check(all(s._caption.isVisible() and s._caption.geometry().top() < min(t.geometry().top() for t in s.flyTiles())
          for s in tab.sections()), "panel titles sit above their icons")
check(dock.height() > 400, "uses the height (%dpx)" % dock.height())

# ---- side layout: tool families as flyout tiles -------------------------
fam = {s.title(): len(s.families()) for s in tab.sections()}
check(fam == {"General": 4, "Helper": 1, "Modeling": 4}, "toolbars split into tool families %s" % fam)
check(all(len(s.flyTiles()) == len(s.families()) for s in tab.sections()), "one tile per family")
check(all(not t.isVisible() for s in tab.sections() for t in s._tiles), "the plain icons are not shown at the side")
modeling._tiles[0].action().setEnabled(False); modeling._tiles[0].action().setEnabled(True); settle()
check(not modeling._tiles[0].isVisible(), "a parked icon stays hidden when its command changes")
ft = modeling.flyTiles()
check(all(t.text().strip() for t in ft), "every tile shows its tool name")
check(all(s._caption.geometry().left() <= 4 for s in tab.sections()), "section headers sit at the left, on the accent bar")
check(ft[1].hasFlyout() and len(ft[1].family()) == 5, "families sit behind a flyout (%d tools)" % len(ft[1].family()))
mw.resizeDocks([dock], [260], QtCore.Qt.Horizontal); settle()
check(ft[0].geometry().top() == ft[1].geometry().top() and modeling.columns() == 2, "two tiles per row at %dpx" % view.width())
check(all(inside_width(t) for t in vt), "two-up tiles fit the panel")
mw.grab().save(os.path.join(OUT, "ribbon_vertical.png"))
first = ft[1].action().text()
ft[1].click(); settle()
check(fired[-1:] == [first], "a click runs the family's main tool (%s)" % first)
pick = ft[1].family()[3]
ft[1]._flyout.popup(QtCore.QPoint(0, 0)); settle()
pick.trigger(); ft[1]._flyout.hide(); settle()
check(ft[1].action() is pick and pick.text() in ft[1].text().replace("\n", " ") or pick.text()[:6] in ft[1].text(),
      "the tool picked from the flyout becomes the main tool (%s)" % pick.text())
again = FCBinding.QtWidgets.QWidget()
from menu.ModernMenu import FlyoutTile
clone = FlyoutTile(ft[1].family(), ft[1]._key)
check(clone.action() is pick, "the choice is remembered next time")
ft[1].setAction(ft[1].family()[0])
ft[1]._flyout.popup(QtCore.QPoint(0, 0)); settle()
ft[1]._flyout.grab().save(os.path.join(OUT, "flyout.png")); ft[1]._flyout.hide()
mw.grab().save(os.path.join(OUT, "ribbon_vertical.png"))
mw.resizeDocks([dock], [170], QtCore.Qt.Horizontal); settle()
check(all(inside_width(t) for t in vt) and modeling.columns() == 1,
      "one tile per row when narrow (%dpx)" % view.width())
menu.dockRequested.emit("top"); settle()
mw.resizeDocks([dock], [menu._bar.sizeHint().height() + 140], QtCore.Qt.Vertical); settle()
check(mw.dockWidgetArea(dock) == QtCore.Qt.TopDockWidgetArea and not menu.isVertical()
      and tab.mode() == "full", "back to the top: horizontal full ribbon")
check(all(fully_visible(t) for s in tab.sections() for t in s._tiles), "top again: every tile visible")
check(PARAMS["BaseApp/ModernUI"].d.get("DockArea") == "top", "top remembered")

sig.mainWindowClosed.emit(); settle()   # as FreeCAD does on exit
print("PySide", PySide6.__version__, "| failures:", len(fails))
sys.exit(1 if fails else 0)
