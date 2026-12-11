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
        "Structure": ["Create part", "Create group"], "Help": ["What's this"],
        "Part Design Helper": ["Create body", "Create sketch", "Validate sketch", "Check geometry"],
        "Part Design Modeling": ["Pad", "Revolution", "Additive loft", "Additive pipe", "Additive helix",
                                 "Pocket", "Hole", "Groove", "Subtractive loft", "Subtractive pipe",
                                 "Subtractive helix", "Fillet", "Chamfer", "Draft", "Thickness",
                                 "Mirrored", "Linear pattern", "Polar pattern", "MultiTransform", "Create sketch"],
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
    def GetBool(self, k, default=False): return self.d.get(k, default)
    def SetBool(self, k, v): self.d[k] = bool(v)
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
FreeCAD.Console = types.SimpleNamespace(PrintMessage=lambda m: None, PrintWarning=lambda m: print('WARN', m.strip()), PrintError=lambda m: print('ERR', m.strip()))
sys.modules["FreeCAD"], sys.modules["FreeCADGui"] = FreeCAD, FreeCADGui

sys.path.insert(0, MUI)
import FCBinding

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

# Start-up as seen in FreeCAD 26.3: the active workbench is not initialised
# yet when Modern UI builds, so name() raises; it initialises a moment later.
# Any ribbon button that becomes its own window, even for a moment (FreeCAD
# logged "Unable to set geometry 30x30 ... RibbonButtonClassWindow").
stray = []
class WindowWatch(QtCore.QObject):
    def eventFilter(self, obj, ev):
        try:
            if ev.type() == QtCore.QEvent.Type.Show and isinstance(obj, QtWidgets.QToolButton) and obj.isWindow():
                stray.append(type(obj).__name__)
        except Exception:
            pass
        return False
watch = WindowWatch(); app.installEventFilter(watch)

FCBinding.run("PartDesignWorkbench")
dock = mw.findChild(QtWidgets.QDockWidget, "Modern Menu")
check(dock is not None, "ribbon dock created while workbench uninitialised")
menu = dock.widget()
mw.show(); app.processEvents()
check(menu.currentTab().sections() == [], "no panels before the workbench initialises")
QtCore.QTimer.singleShot(150, wbs["PartDesignWorkbench"]._initialise)
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(600, loop.quit); loop.exec()
check(not stray, "start-up: no button pops up as its own window (%d seen)" % len(stray))

check(menu._combo.count() == 2, "workspace dropdown lists both workbenches")
check(menu.currentTitle() == "Part Design", "dropdown follows the active workbench")
tab = menu.currentTab()
titles = [s.title() for s in tab.sections()]
check(titles == ["Helper", "Modeling", "Views"], "workflow order, views last: %s" % titles)
alltexts = [a.text() for s in tab.sections() for a in s.actions_()]
check(not any(x in alltexts for x in ("Save", "Undo", "Paste", "What's this")), "keyboard-shortcut commands left out")
htexts = [a.text() for a in tab.sections()[0].actions_()]
check(htexts[:3] == ["Create part", "Create group", "Create body"], "Create part sits beside Create body: %s" % htexts[:4])
views = tab.sections()[2]
check([a.text() for a in views.actions_()] == ["Isometric", "Front", "Top", "Right"] and all(not t.isLarge() for t in views._tiles), "Views panel: small icons")
modeling = tab.sections()[1]
check("Create sketch" not in [a.text() for a in modeling.actions_()], "a command already in an earlier panel is not repeated")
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
# auto-hide dock opened by hovering, and pinned open: both must stay resizable
def drag_ok(d):
    widths = []
    for w in (330, 190):
        mw.resizeDocks([d], [w], QtCore.Qt.Horizontal); settle(); widths.append(d.width())
    return abs(widths[0] - 330) <= 2 and abs(widths[1] - 190) <= 2, widths
app.sendEvent(tree, QtCore.QEvent(QtCore.QEvent.Type.Enter)); settle()
okH, wH = drag_ok(tree)
check(okH, "a hover-opened dock can be dragged wider and narrower %s" % wH)
pinobj[0].pin(); settle()
okP, wP = drag_ok(tree)
check(okP, "a pinned-open dock can be dragged wider and narrower %s" % wP)
pinobj[0].pin(); settle()
mw.resizeDocks([tree], [24], QtCore.Qt.Horizontal); settle()
check(not menu._minBtn.isVisible(), "auto-hide button hidden when docked at the side")
view = menu._stack.currentWidget().viewport()
def inside_width(w):
    r = QtCore.QRect(w.mapTo(view, QtCore.QPoint(0, 0)), w.size())
    return w.isVisible() and r.left() >= 0 and r.right() <= view.width()
vt = [b for s in tab.sections() for blk in s.blocks() for b in blk.buttons()]
check(all(inside_width(t) for t in vt), "icons wrap inside the side panel (%d/%d, panel %dpx)"
      % (sum(inside_width(t) for t in vt), len(vt), view.width()))
check(all(s._caption.isVisible() and s._caption.mapTo(s, QtCore.QPoint(0, 0)).y() < min(t.mapTo(s, QtCore.QPoint(0, 0)).y() for t in s.flyTiles())
          for s in tab.sections()), "panel titles sit above their icons")
check(dock.height() > 400, "uses the height (%dpx)" % dock.height())

# ---- side layout: family blocks, everything visible ---------------------
fam = {s.title(): len(s.families()) for s in tab.sections()}
check(fam == {"Helper": 2, "Modeling": 4, "Views": 1}, "toolbars split into tool families %s" % fam)
check(all(len(s.blocks()) == len(s.families()) for s in tab.sections()), "one block per family")
check(all(not t.isVisible() for s in tab.sections() for t in s._tiles), "the top-layout icons are not shown at the side")
modeling._tiles[0].action().setEnabled(False); modeling._tiles[0].action().setEnabled(True); settle()
check(not modeling._tiles[0].isVisible(), "a parked icon stays hidden when its command changes")
def shown(s):
    return [b for blk in s.blocks() for b in blk.buttons() if b.isVisible()]
check(all(len(shown(s)) == len(s.actions_()) for s in tab.sections()),
      "every command is visible at the side, nothing hidden (%s)" %
      {s.title(): "%d/%d" % (len(shown(s)), len(s.actions_())) for s in tab.sections()})
check(all(inside_width(b) for s in tab.sections() for b in shown(s)), "all of them fit the panel width")
mw.resizeDocks([dock], [260], QtCore.Qt.Horizontal); settle()
blk = modeling.blocks()[1]
check(not blk.isStacked() and all(i.geometry().left() >= blk.tile.geometry().right() for i in blk.icons),
      "a family's other tools sit beside its named tile (ANSYS-style)")
check(all(blk.tile.geometry().top() <= i.geometry().top() < blk.tile.geometry().bottom() + 34 for i in blk.icons),
      "the icons stay level with their tile")
check(all(t.text().strip() for t in modeling.flyTiles()), "every family tile shows its tool name")
clipped = [t.text() for s in tab.sections() for t in s.flyTiles()
           if "…" in t.text()
           or any(t.fontMetrics().horizontalAdvance(line) > t.labelRoom() for line in t.text().split("\n"))]
check(not clipped, "no tile name is cut short at %dpx %s" % (view.width(), clipped))
check(not any(t.hasFlyout() for t in modeling.flyTiles()), "no hidden flyouts")
img = blk.tile.grab().toImage()
card = img.pixelColor(img.width() // 2, 3)
check(card.name().upper() == T.DARK["card"].upper(), "family tiles are drawn as cards (%s)" % card.name())
first = blk.tile.action().text()
blk.tile.click(); settle()
check(fired[-1:] == [first], "the named tile runs its tool (%s)" % first)
blk.icons[2].click(); settle()
check(fired[-1:] == [blk.icons[2].action().text()] and blk.tile.action().text() == first,
      "icons run their own tool; the tile doesn't change")
check(modeling.columns() == 1, "one block per row in a %dpx panel" % view.width())
mw.grab().save(os.path.join(OUT, "ribbon_vertical.png"))
mw.resizeDocks([dock], [520], QtCore.Qt.Horizontal); settle()
b0, b1 = modeling.blocks()[0], modeling.blocks()[1]
check(modeling.columns() == 2 and b0.geometry().top() == b1.geometry().top(), "two blocks per row when wide (%dpx)" % view.width())
mw.grab().save(os.path.join(OUT, "ribbon_vertical_wide.png"))
mw.resizeDocks([dock], [260], QtCore.Qt.Horizontal); settle()
mw.grab().save(os.path.join(OUT, "ribbon_vertical.png"))
mw.resizeDocks([dock], [170], QtCore.Qt.Horizontal); settle()
check(all(inside_width(t) for t in vt if t.isVisible()) and modeling.columns() == 1,
      "one tile per row when narrow (%dpx)" % view.width())
nb = modeling.blocks()[1]
check(nb.isStacked() and all(i.geometry().top() > nb.tile.geometry().bottom() for i in nb.icons),
      "narrow: the icons move under their tile")
menu.dockRequested.emit("top"); settle()
mw.resizeDocks([dock], [menu._bar.sizeHint().height() + 140], QtCore.Qt.Vertical); settle()
check(mw.dockWidgetArea(dock) == QtCore.Qt.TopDockWidgetArea and not menu.isVertical()
      and tab.mode() == "full", "back to the top: horizontal full ribbon")
check(all(fully_visible(t) for s in tab.sections() for t in s._tiles), "top again: every tile visible")
check(PARAMS["BaseApp/ModernUI"].d.get("DockArea") == "top", "top remembered")

check(not stray, "no button ever pops up as its own window (%d seen: %s)" % (len(stray), sorted(set(stray))))
# ---- saved default layout --------------------------------------------------
mw.resize(760, 620); settle()
mw.resizeDocks([dock], [300], QtCore.Qt.Horizontal) if mw.dockWidgetArea(dock) != QtCore.Qt.TopDockWidgetArea else None
settle()
pins = {o.objectName(): o for o in FCBinding._pinObjects(mw)}
if pins["Combo Viewpin"].autoHide == 1: pins["Combo Viewpin"].pin()
settle()
before = (mw.size().width(), mw.size().height(), pins["Combo Viewpin"].autoHide)
FCBinding.saveLayout(mw)
mw.resize(520, 430); mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock); settle()
if pins["Combo Viewpin"].autoHide == 0: pins["Combo Viewpin"].pin()
settle()
check(FCBinding.restoreLayout(mw), "the saved layout is restored")
settle()
after = (mw.size().width(), mw.size().height(), pins["Combo Viewpin"].autoHide)
check(mw.dockWidgetArea(dock) == QtCore.Qt.RightDockWidgetArea, "restoring leaves dock places to FreeCAD (overlay-safe)")
mw.addDockWidget(QtCore.Qt.TopDockWidgetArea, dock); settle()
check(after == before, "window size and pinned docks come back %s -> %s" % (before, after))
# ---- preference: open Clipping with each 3D view --------------------------
ran = []
FreeCADGui.runCommand = lambda c: ran.append(c)
FreeCADGui.activeView = lambda: types.SimpleNamespace(getCameraNode=lambda: None)
mdi = QtWidgets.QMdiArea(); mw.setCentralWidget(mdi); FCBinding.watchClipping(mw)
def newView():
    sw = mdi.addSubWindow(QtWidgets.QWidget()); sw.show(); mdi.setActiveSubWindow(sw); settle()
newView()
check(ran == [], "Clipping stays closed when the preference is off")
menu._clipAct.setChecked(True)
check(PARAMS["BaseApp/ModernUI"].d.get("ClippingAtStartup") is True, "Clipping preference saved from the menu")
newView()
check(ran == ["Std_ToggleClipPlane"], "Clipping opens with a 3D view when the preference is on %s" % ran)
clipDock = QtWidgets.QDockWidget("Clipping", mw); clipDock.setObjectName("Clipping")
mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, clipDock); clipDock.show(); settle()
newView()
check(ran == ["Std_ToggleClipPlane"], "an open Clipping panel isn't toggled shut by the next view")
menu._clipAct.setChecked(False)
# ---- the transparent Tree view is FreeCAD's, not the collapse helper's -----
from dock import ModernDock as MD
tv = QtWidgets.QDockWidget("Tree View", mw); tv.setObjectName("Tree view")
mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, tv); tv.show(); settle()
check(not mw.findChildren(QtCore.QObject, "Tree viewpin") and tv.titleBarWidget() is None,
      "Tree view left alone by the auto-hide helper (overlay keeps working)")
fl = QtWidgets.QDockWidget("", mw); fl.setObjectName(""); mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, fl)
fl.setFloating(True); fl.hide(); MD.ModernDock(fl)
ovl = QtWidgets.QSplitter(mw); tv.setParent(ovl); tv.show(); settle()   # as FreeCAD's overlay does
app.sendEvent(fl, QtCore.QEvent(QtCore.QEvent.Type.Leave)); settle()
check(tv.maximumHeight() > 1000, "an area-less dock's collapse doesn't crush the overlay Tree view (max %d)" % tv.maximumHeight())
nd = QtWidgets.QDockWidget("New panel", mw); nd.setObjectName("New panel")
mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, nd); settle()      # e.g. FreeCAD adding a panel on Create body
check(not mw.findChildren(QtCore.QObject, "Tree viewpin") and tv.maximumHeight() > 1000,
      "a new panel appearing doesn't re-attach the collapse helper to the Tree view (max %d)" % tv.maximumHeight())
ov = QtWidgets.QDockWidget("Other", None); ov.setObjectName("Overlaid"); sp = QtWidgets.QSplitter(); ov.setParent(sp)
check(not MD.managed(ov), "a dock inside an overlay panel is left alone")
# ---- auto-hide: right side only; tabbed right docks open from their tabs ----
from dock import ModernDock as MD2
mw.resize(780, 620); settle()
lft = QtWidgets.QDockWidget("Left panel", mw); lft.setObjectName("Left panel"); lft.setWidget(QtWidgets.QLabel("L"))
mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, lft); lft.show(); settle()
check(lft.width() > 60 and lft.maximumWidth() > 1000, "left-hand panels don't auto-hide (w %d)" % lft.width())
rs = []
for n in ("Report", "Selection", "Python"):
    d = QtWidgets.QDockWidget(n, mw); d.setObjectName(n); d.setWidget(QtWidgets.QLabel(n))
    mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, d); d.show(); rs.append(d)
mw.tabifyDockWidget(rs[0], rs[1]); mw.tabifyDockWidget(rs[0], rs[2]); rs[0].raise_(); settle()
for d in rs:
    if MD2._pinOf(d) is None: MD2.ModernDock(d)
settle()
check(all(d.maximumWidth() <= 24 for d in rs), "right-hand tabs start collapsed")
hov = mw.findChild(QtCore.QObject, "MUITabHover"); hov.attach()
bar = [b for b in mw.findChildren(QtWidgets.QTabBar) if b.parent() is mw and b.isVisible() and hov._sideOf(b) == QtCore.Qt.RightDockWidgetArea][0]
i = [bar.tabText(j) for j in range(bar.count())].index("Python")
QtGui.QCursor.setPos(bar.mapToGlobal(bar.tabRect(i).center()))
app.sendEvent(bar, QtCore.QEvent(QtCore.QEvent.Type.Enter)); settle()
check(bar.currentIndex() == i and rs[2].isVisible() and rs[2].maximumWidth() > 1000,
      "hovering a back tab (Python) brings it forward and opens the strip")
QtGui.QCursor.setPos(mw.mapToGlobal(QtCore.QPoint(300, 300)))
front = [d for d in rs if d.isVisible()][0]
QtGui.QCursor.setPos(front.mapToGlobal(QtCore.QPoint(-6, front.height() // 2)))   # on the resize handle
app.sendEvent(front, QtCore.QEvent(QtCore.QEvent.Type.Leave))
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(1000, loop.quit); loop.exec(); settle()
check(front.maximumWidth() > 1000, "parked on the resize handle, the side stays open (max %d)" % front.maximumWidth())
QtGui.QCursor.setPos(mw.mapToGlobal(QtCore.QPoint(300, 300)))
app.sendEvent(bar, QtCore.QEvent(QtCore.QEvent.Type.Leave))
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(1000, loop.quit); loop.exec(); settle()
check(all(d.maximumWidth() <= 24 for d in rs), "leaving the strip collapses it again")
bare = QtWidgets.QDockWidget("Bare", mw); bare.setObjectName("Bare panel")
mw.removeEventFilter(mw.findChildren(QtCore.QObject, "Reportpin")[0]) if False else None
mw.blockSignals(True)
mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, bare); bare.show(); settle()
for o in mw.findChildren(QtCore.QObject, "Bare panelpin"): o.setObjectName("gone")   # a dock with no helper
mw.blockSignals(False)
errs = []
old_hook = sys.excepthook; sys.excepthook = lambda *a: errs.append(a[1])
app.sendEvent(rs[0], QtCore.QEvent(QtCore.QEvent.Type.Enter)); settle()
sys.excepthook = old_hook
check(not errs, "hovering the right side with a helper-less dock there raises nothing %s" % [str(e) for e in errs])
# a late, wide tool panel (FreeCAD's Clipping form wants ~450px) joining the tabs
fat = QtWidgets.QWidget(); fat.setMinimumWidth(450)
clipd = QtWidgets.QDockWidget("Clipping", mw); clipd.setObjectName("Clipping late"); clipd.setWidget(fat)
mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, clipd); mw.tabifyDockWidget(rs[0], clipd); clipd.show(); settle()
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(1300, loop.quit); loop.exec(); settle()   # the sweep runs each second
check(clipd.width() <= 30, "a late wide panel in the tabs still collapses (w %d)" % clipd.width())
app.sendEvent(clipd, QtCore.QEvent(QtCore.QEvent.Type.Enter)); settle()
mw.resizeDocks([clipd], [260], QtCore.Qt.Horizontal); settle()
check(clipd.width() <= 270, "opened, it can be dragged narrower than its form (w %d)" % clipd.width())
QtGui.QCursor.setPos(mw.mapToGlobal(QtCore.QPoint(200, 300)))
app.sendEvent(clipd, QtCore.QEvent(QtCore.QEvent.Type.Leave))
loop = QtCore.QEventLoop(); QtCore.QTimer.singleShot(1000, loop.quit); loop.exec(); settle()
# ---- Clipping re-stacked top to bottom for a narrow side panel ------------
form = QtWidgets.QWidget(); grid = QtWidgets.QGridLayout(form)
parts = {}
for row, ax in enumerate("XYZ"):
    g = QtWidgets.QGroupBox("Clipping " + ax); g.setCheckable(True)
    h = QtWidgets.QHBoxLayout(g)
    lab = QtWidgets.QLabel("Offset"); sp = QtWidgets.QDoubleSpinBox(); sp.setMinimumWidth(120); fl = QtWidgets.QPushButton("Flip")
    h.addWidget(lab); h.addWidget(sp); h.addWidget(fl)
    grid.addWidget(g, row // 2, row % 2)
    parts[ax] = (g, lab, sp, fl)
gv = QtWidgets.QGroupBox("View"); gl = QtWidgets.QGridLayout(gv)
for c, n in enumerate(("Direction X", "Direction Y", "Direction Z")):
    gl.addWidget(QtWidgets.QLabel(n), 0, c); gl.addWidget(QtWidgets.QDoubleSpinBox(), 1, c)
grid.addWidget(gv, 2, 0, 1, 2)
wideBefore = form.minimumSizeHint().width()
cd = QtWidgets.QDockWidget("Clipping", mw); cd.setObjectName("Clipping"); cd.setWidget(form)
mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, cd); cd.show(); settle()
FCBinding.stackClipping(mw); settle()
form.adjustSize(); settle()
def top(w): return w.mapTo(form, QtCore.QPoint(0, 0)).y()
ok = all(top(lab) < top(sp) < top(fl) for g, lab, sp, fl in parts.values())
check(ok, "each axis reads down: Offset, its field, then Flip")
check(top(parts["X"][0]) < top(parts["Y"][0]) < top(parts["Z"][0]) < top(gv), "X, Y, Z and View boxes one under the other")
check(form.minimumSizeHint().width() < min(wideBefore, 200), "Clipping fits a narrow panel (min %d, was %d)" % (form.minimumSizeHint().width(), wideBefore))
seen = []; parts["Y"][2].valueChanged.connect(lambda v: seen.append(v)); parts["Y"][2].setValue(3.0)
check(seen == [3.0] and parts["Y"][0].isCheckable(), "the same controls still work (offset, axis on/off)")
check(not FCBinding.stackVertically(form), "stacked once only")
mw.removeDockWidget(cd)
app.removeEventFilter(watch)
sig.mainWindowClosed.emit(); settle()   # as FreeCAD does on exit
print("PySide", PySide6.__version__, "| failures:", len(fails))
sys.exit(1 if fails else 0)
