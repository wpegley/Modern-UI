# ************************************************************************
# * Modern UI ribbon for FreeCAD 26.3                                    *
# * Originally based on PyQtRibbon (C) 2014 RoadrunnerWMC, GPL v3+.      *
# * Rebuilt in a Fusion/ANSYS-style layout: workspace dropdown, labelled *
# * command panels with overflow menus, command search, light/dark theme.*
# ************************************************************************
"""The ribbon widget.

Layout:

    [ App ▾ ] WORKSPACE [ Part Design      ▾ ]          [ Search commands… ] [^]
    ---------------------------------------------------------------------------
    [big][big] ▫▫▫  |  [big] ▫▫▫ ▫▫▫  |  ...
        SKETCH ▾    |     CREATE ▾    |

Every panel caption is a dropdown listing every command of that panel, so
commands that don't fit are still one click away.
"""

from PySide import QtCore, QtGui, QtWidgets
from menu.FileMenu import QFileMenu
from menu import theme

Qt = QtCore.Qt

LARGE_ICON = 32
SMALL_ICON = 20
STRIP_ICON = 20          # all tiles in the compact one-row strip
STRIP_HEIGHT = 34        # ribbon height of the strip (px)
VERTICAL_WIDTH = 260     # preferred width when docked beside the tree view
TILE_ICON = 24           # side layout: family tile icon
TILE_HEIGHT = 34         # side layout: family tile height (44 was too airy)
TILE_MIN_2COL = 470      # side panel width at which family blocks go two-up
TILE_WIDTH = 128         # named tile width when its icons sit beside it
TILE_STACK_BELOW = 230   # narrower than this: icons go under the tile
LARGE_WIDTH = 68         # px, Fusion-like fixed tile width
MAX_LARGE = 2            # large tiles per panel, the rest are compact
MAX_SMALL_COLS = 4       # compact columns per panel before overflow


def _tooltip(action):
    """Rich tooltip: bold name, description, shortcut."""
    name = action.text().replace("&", "")
    tip = action.statusTip() or action.toolTip() or ""
    if tip.replace("&", "") == name:
        tip = ""
    sc = action.shortcut().toString(QtGui.QKeySequence.SequenceFormat.NativeText)
    html = "<b>{}</b>".format(_esc(name))
    if sc:
        html += "&nbsp;&nbsp;<span style='color:gray'>{}</span>".format(_esc(sc))
    if tip:
        html += "<br/>" + _esc(tip)
    return "<div style='max-width:320px'>{}</div>".format(html)


def _wrap2(text, fm, width):
    """Fusion-style tile label: up to two lines, second line elided."""
    if fm.horizontalAdvance(text) <= width:
        return text
    words = text.split()
    line1 = ""
    while words:
        trial = (line1 + " " + words[0]).strip()
        if fm.horizontalAdvance(trial) > width and line1:
            break
        line1 = trial
        words.pop(0)
    line1 = fm.elidedText(line1, Qt.ElideRight, width)
    if not words:
        return line1
    return line1 + "\n" + fm.elidedText(" ".join(words), Qt.ElideRight, width)


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class FlowLayout(QtWidgets.QLayout):
    """Left-to-right layout that wraps to the next row (vertical docking)."""

    def __init__(self, parent=None, spacing=2):
        super().__init__(parent)
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QtCore.QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QtCore.QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, rect, test):
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            if it.widget() is not None and not it.widget().isVisibleTo(it.widget().parentWidget()):
                continue
            hint = it.sizeHint()
            nx = x + hint.width() + self._sp
            if nx - self._sp > rect.right() + 1 and line > 0:
                x = rect.x()
                y += line + self._sp
                nx = x + hint.width() + self._sp
                line = 0
            if not test:
                it.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x = nx
            line = max(line, hint.height())
        return y + line - rect.y()


class RibbonButton(QtWidgets.QToolButton):
    """A button that mirrors a FreeCAD QAction without touching the action.

    setDefaultAction() would show the action's full text, and changing that
    text would rename the command everywhere in FreeCAD. This button keeps
    its own (elided) label and follows the action's icon, enabled and
    checked state.
    """

    def __init__(self, action, large, menu=None, parent=None):
        super().__init__(parent)
        self._action = action
        self._large = large
        self.setProperty("mui_large", "true" if large else "false")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.NoFocus)
        s = LARGE_ICON if large else SMALL_ICON
        self.setIconSize(QtCore.QSize(s, s))
        if large:
            self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.setFixedWidth(LARGE_WIDTH)
            self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed,
                               QtWidgets.QSizePolicy.Policy.Expanding)
        else:
            self.setToolButtonStyle(Qt.ToolButtonIconOnly)
            self.setFixedSize(SMALL_ICON + 10, SMALL_ICON + 10)
        sub = menu or action.menu()
        if sub is not None:
            self.setMenu(sub)
            self.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.clicked.connect(self._trigger)
        action.changed.connect(self._sync)
        self._sync()

    def action(self):
        return self._action

    def isLarge(self):
        return self._large

    def setCompact(self, compact):
        """Strip mode: every tile becomes an icon-only button of one height."""
        self._compact = compact
        if not self._large:
            return
        if compact:
            self.setToolButtonStyle(Qt.ToolButtonIconOnly)
            self.setIconSize(QtCore.QSize(STRIP_ICON, STRIP_ICON))
            self.setFixedSize(STRIP_ICON + 10, STRIP_ICON + 10)
        else:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.setIconSize(QtCore.QSize(LARGE_ICON, LARGE_ICON))
            self.setFixedWidth(LARGE_WIDTH)

    def _trigger(self):
        a = self._action
        if a is not None and a.isEnabled():
            a.trigger()
        self._sync()

    def _sync(self):
        a = self._action
        try:
            self.setIcon(a.icon())
            self.setEnabled(a.isEnabled())
            # A parked tile belongs to the other layout; never re-show it.
            # Never show a button that has no parent yet: Qt would make it
            # a top-level window (Windows then logs "Unable to set
            # geometry 30x30 ... RibbonButtonClassWindow").
            if self.parentWidget() is not None:
                self.setVisible(a.isVisible() and not getattr(self, "_parked", False))
            self.setCheckable(a.isCheckable())
            if a.isCheckable():
                self.setChecked(a.isChecked())
            self.setToolTip(_tooltip(a))
            self.setStatusTip(a.statusTip())
            if self._large:
                self.setText(_wrap2(a.text().replace("&", ""), self.fontMetrics(), LARGE_WIDTH - 6))
        except RuntimeError:
            # the C++ action was deleted (workbench reloaded)
            self._action = None
            self.setEnabled(False)


def _prefs():
    try:
        import FreeCAD
        return FreeCAD.ParamGet("User parameter:BaseApp/ModernUI/Flyouts")
    except Exception:
        return None


class FlyoutTile(RibbonButton):
    """A tool family on one tile (side layout), ANSYS/Fusion style.

    The tile shows the family's main tool with icon and name. A quick click
    runs it; press-and-hold, right-click or the corner marker opens the
    flyout with the whole family. Whatever is picked from the flyout
    becomes the tile's main tool and is remembered (prefs key).
    """

    _family = ()
    _key = ""
    _flyout = None

    def __init__(self, actions, key, extraMenu=None, parent=None):
        family = list(actions)
        primary = family[0]
        pref = _prefs()
        saved = pref.GetString(key, "") if pref is not None and key else ""
        for a in family:
            if saved and a.text().replace("&", "") == saved:
                primary = a
        super().__init__(primary, False, None, parent)
        self._family = family
        self._key = key
        self.setObjectName("MUIFlyTile")
        # created with a parent, it was styled before it had this name
        self.style().unpolish(self)
        self.style().polish(self)
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setIconSize(QtCore.QSize(TILE_ICON, TILE_ICON))
        self.setFixedHeight(TILE_HEIGHT)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                           QtWidgets.QSizePolicy.Policy.Fixed)
        self._flyout = None
        if len(self._family) > 1:
            m = QtWidgets.QMenu(self)
            m.setObjectName("MUIMenu")
            m.setToolTipsVisible(True)
            if theme.CURRENT:
                m.setStyleSheet(theme.menu_css(theme.CURRENT))
            for a in self._family:
                m.addAction(a)
            m.triggered.connect(self._promote)
            self._flyout = m
        elif extraMenu is not None or primary.menu() is not None:
            self._flyout = extraMenu or primary.menu()
        if self._flyout is not None:
            self.setMenu(self._flyout)
            # a family flyout opens on hold; FreeCAD's own dropdown commands
            # keep their visible arrow
            self.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.DelayedPopup
                              if len(self._family) > 1 else
                              QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self._sync()

    def family(self):
        return list(self._family)

    def hasFlyout(self):
        return self._flyout is not None

    def setAction(self, action):
        """Swap the main tool (keeps following the new action's state)."""
        old = self._action
        if old is action:
            return
        try:
            old.changed.disconnect(self._sync)
        except (RuntimeError, TypeError):
            pass
        self._action = action
        action.changed.connect(self._sync)
        self._sync()

    def _promote(self, action):
        if action in self._family:
            self.setAction(action)
            pref = _prefs()
            if pref is not None and self._key:
                pref.SetString(self._key, action.text().replace("&", ""))

    def setCompact(self, compact):
        pass                      # tiles have one form

    def labelRoom(self):
        """Text width that really fits: tile minus 8px padding each side,
        2px border, the icon and Qt's icon-to-text gap (and a menu arrow)."""
        return self.width() - TILE_ICON - 30 - (14 if self._flyout else 0)

    def _label(self):
        a = self._action
        if a is None:
            return
        room = self.labelRoom()
        self.setText(_wrap2(a.text().replace("&", ""), self.fontMetrics(), max(40, room)))

    def _sync(self):
        super()._sync()
        try:
            self._label()
            if len(self._family) > 1:
                names = ", ".join(x.text().replace("&", "") for x in self._family)
                self.setToolTip(_tooltip(self._action) +
                                "<div style='color:gray;margin-top:4px'>Hold or right-click: "
                                + _esc(names) + "</div>")
        except RuntimeError:
            pass

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._label()

    def contextMenuEvent(self, ev):
        if self._flyout is not None:
            self.showMenu()
        else:
            super().contextMenuEvent(ev)

    def sizeHint(self):
        return QtCore.QSize(110, TILE_HEIGHT)

    def minimumSizeHint(self):
        return QtCore.QSize(TILE_ICON + 24, TILE_HEIGHT)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self._flyout is None or len(self._family) < 2:
            return
        # ANSYS-style corner marker: this tile has a family behind it
        t = theme.CURRENT or theme.LIGHT
        qp = QtGui.QPainter(self)
        qp.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QtGui.QColor(t["accent"]))
        r = self.rect().adjusted(0, 0, -3, -3)
        tri = QtGui.QPolygonF([QtCore.QPointF(r.right() - 7, r.bottom()),
                               QtCore.QPointF(r.right(), r.bottom()),
                               QtCore.QPointF(r.right(), r.bottom() - 7)])
        qp.drawPolygon(tri)


class FamilyBlock(QtWidgets.QWidget):
    """Side layout: one tool family, everything visible.

    The family's first tool is a named tile (the family's purpose); the rest
    of the family sits right under it as small icons. Nothing is hidden and
    nothing moves, so positions stay put for muscle memory.
    """

    def __init__(self, family, extraMenus, parent=None):
        super().__init__(parent)
        self.setObjectName("MUIFamily")
        # ANSYS-style: named tile on the left, the family's icons in a small
        # grid to its right; stacked (icons below) when the panel is narrow
        self._lay = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight, self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(4)
        self.tile = FlyoutTile([family[0]], "", extraMenus.get(family[0]), self)
        self._lay.addWidget(self.tile, 0, Qt.AlignTop)
        self.icons = []
        self._flow = None
        if len(family) > 1:
            self._flow = FlowLayout(spacing=2)
            for a in family[1:]:
                b = RibbonButton(a, False, extraMenus.get(a), self)
                self._flow.addWidget(b)
                self.icons.append(b)
            self._lay.addLayout(self._flow, 1)
        self._stacked = None
        self.setStacked(False)

    def setStacked(self, stacked):
        if stacked == self._stacked:
            return
        self._stacked = stacked
        self._lay.setDirection(QtWidgets.QBoxLayout.Direction.TopToBottom if stacked
                               else QtWidgets.QBoxLayout.Direction.LeftToRight)
        if stacked or self._flow is None:
            self.tile.setMinimumWidth(0)
            self.tile.setMaximumWidth(16777215)
        else:
            self.tile.setFixedWidth(TILE_WIDTH)
        if self._flow is not None:
            self._flow.setContentsMargins(6 if stacked else 0, 0, 0, 0)

    def isStacked(self):
        return self._stacked

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        # room for the tile plus at least two icons beside it?
        self.setStacked(self.width() < TILE_WIDTH + 4 + 2 * (SMALL_ICON + 12))

    def buttons(self):
        return [self.tile] + self.icons


class QModernSection(QtWidgets.QWidget):
    """A ribbon panel: tiles on top, a caption dropdown underneath."""

    def __init__(self, title, numRow=3, maxCols=None):
        super().__init__()
        self.setObjectName("MUIPanel")
        self._rows = max(2, int(numRow))
        self._maxCols = maxCols or MAX_SMALL_COLS
        self._title = title
        self._actions = []
        self._tiles = []
        self._mode = "full"
        self._large = 0
        self._col = 0
        self._row = 0
        self._shortcuts = []
        self._groups = [[]]          # tool families, split at separators
        self._extraMenus = {}        # FreeCAD's own dropdown menus per action
        self._flyTiles = []
        self._flyDirty = False
        self._rebuildQueued = False
        self._cols = 2

        self._grid = self._newGrid()

        self._menu = QtWidgets.QMenu(self)
        self._menu.setObjectName("MUIMenu")
        self._menu.setToolTipsVisible(True)
        if theme.CURRENT:
            self._menu.setStyleSheet(theme.menu_css(theme.CURRENT))

        self._caption = QtWidgets.QToolButton()
        self._caption.setObjectName("MUICaption")
        self._caption.setText(title.upper() + "  ▾")
        self._caption.setMenu(self._menu)
        self._caption.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self._caption.setAutoRaise(True)
        self._caption.setFocusPolicy(Qt.NoFocus)
        self._caption.setToolTip("All {} commands".format(title))

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 0)
        lay.setSpacing(1)
        lay.addLayout(self._grid, 1)
        lay.addWidget(self._caption, 0, Qt.AlignHCenter)

    def _newGrid(self):
        g = QtWidgets.QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        if getattr(self, "_mode", "full") == "vertical":
            g.setHorizontalSpacing(4)
            g.setVerticalSpacing(3)
        else:
            g.setHorizontalSpacing(2)
            g.setVerticalSpacing(1)
        return g

    def title(self):
        return self._title

    def setTitle(self, title):
        self._title = title
        self._setCaptionText()

    def _setCaptionText(self):
        if self._mode == "vertical":
            self._caption.setText("{}   {}  ▾".format(self._title.upper(), len(self._actions)))
        else:
            self._caption.setText(self._title.upper() + "  ▾")

    def actions_(self):
        return list(self._actions)

    # ---- tool families (side layout) ------------------------------------
    def families(self):
        return [g for g in self._groups if g]

    def blocks(self):
        return list(self._flyTiles)

    def flyTiles(self):
        """The named main tile of each family."""
        return [b.tile for b in self._flyTiles]

    def _buildFlyTiles(self):
        for b in self._flyTiles:
            b.deleteLater()
        self._flyTiles = [FamilyBlock(fam, self._extraMenus, self) for fam in self.families()]
        self._flyDirty = False

    def setColumns(self, n):
        n = max(1, int(n))
        if n != self._cols:
            self._cols = n
            if self._mode == "vertical":
                self._rebuild()

    def columns(self):
        return self._cols

    def addAction(self, action, menu=None, large=None):
        """Add a command. Returns the tile, or None when it overflowed."""
        self._actions.append(action)
        self._menu.addAction(action)
        self._groups[-1].append(action)
        if menu is not None:
            self._extraMenus[action] = menu
        self._flyDirty = True
        if self._mode == "vertical" and not self._rebuildQueued:
            self._rebuildQueued = True
            QtCore.QTimer.singleShot(0, self._rebuild)
        if large is None:
            large = self._large < MAX_LARGE
        if not large:
            smalls = len(self._tiles) - self._large
            if smalls >= self._maxCols * self._rows:
                return None                 # reachable from the caption menu
        btn = RibbonButton(action, large, menu, self)
        if large:
            self._large += 1
        self._tiles.append(btn)
        btn.setCompact(self._mode != "full")
        self._place(btn)
        return btn

    def _park(self, w, parked):
        w._parked = parked
        if parked:
            w.hide()
        elif w.parentWidget() is None:
            return                      # showing it now would open a window
        else:
            a = w.action()
            try:
                w.setVisible(a is None or a.isVisible())
            except RuntimeError:
                w.show()

    def _place(self, btn):
        """Put one tile into the grid according to the current mode."""
        if self._mode == "vertical":
            self._park(btn, True)       # the side layout shows family tiles
            return
        if self._mode == "strip":
            self._grid.addWidget(btn, 0, self._col, Qt.AlignLeft | Qt.AlignVCenter)
            self._col += 1
            return
        if btn.isLarge():
            if self._row:
                self._col += 1
                self._row = 0
            self._grid.addWidget(btn, 0, self._col, self._rows, 1)
            self._col += 1
            return
        self._grid.addWidget(btn, self._row, self._col, Qt.AlignLeft | Qt.AlignTop)
        self._row += 1
        if self._row == self._rows:
            self._row = 0
            self._col += 1

    def setMode(self, mode):
        """'full': tiles + labels + caption below.
        'strip': one row of icons, no caption.
        'vertical': header on top, one tile per tool family, 2 or 1 columns."""
        if mode == self._mode:
            return
        self._mode = mode
        self._rebuild()

    def _rebuild(self):
        self._rebuildQueued = False
        mode = self._mode
        # A QGridLayout keeps its old row count and minimum heights after
        # takeAt(), which left strip tiles below a 40px ribbon. Rebuild the
        # whole panel layout instead.
        outer = self.layout()
        old = self._grid
        while old.count():
            old.takeAt(0)
        outer.removeItem(old)
        outer.removeWidget(self._caption)
        old.deleteLater()
        self._grid = self._newGrid()
        if mode == "vertical":
            # QToolButton ignores text-align, so align the header itself
            outer.addWidget(self._caption, 0, Qt.AlignLeft)
            outer.addLayout(self._grid, 0)
        else:
            outer.addLayout(self._grid, 1)
            outer.addWidget(self._caption, 0, Qt.AlignHCenter)
        self._col = self._row = 0
        for btn in self._tiles:
            btn.setCompact(mode != "full")
            if mode != "vertical":
                self._park(btn, False)
            self._place(btn)
        if mode == "vertical":
            if self._flyDirty:
                self._buildFlyTiles()
            for i, t in enumerate(self._flyTiles):
                self._grid.addWidget(t, i // self._cols, i % self._cols, Qt.AlignTop)
                t.show()
            for c in range(self._cols):
                self._grid.setColumnStretch(c, 1)
        else:
            for t in self._flyTiles:
                t.hide()
        self._caption.setProperty("mui_vertical", "true" if mode == "vertical" else "false")
        self._caption.style().unpolish(self._caption)
        self._caption.style().polish(self._caption)
        self._caption.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred,
                                    QtWidgets.QSizePolicy.Policy.Fixed)
        self._setCaptionText()
        self._caption.setVisible(mode != "strip")
        outer.setSpacing(3 if mode == "vertical" else 1)
        outer.setContentsMargins(*((2, 0, 2, 2) if mode == "vertical" else
                                   (4, 1 if mode == "full" else 0, 4, 0)))

    def mode(self):
        return self._mode

    def addSeparator(self):
        self._menu.addSeparator()
        if self._groups[-1]:
            self._groups.append([])      # separators split tool families

    def overflowCount(self):
        return len(self._actions) - len(self._tiles)


class QModernTab(QtWidgets.QWidget):
    """The panels of one workspace (workbench)."""

    _shortcutAdded = QtCore.Signal()

    def __init__(self, title):
        super().__init__()
        self._title = title
        self._sections = []
        self._mode = "full"
        self._lay = QtWidgets.QHBoxLayout(self)
        self._lay.setContentsMargins(6, 4, 6, 2)
        self._lay.setSpacing(2)
        self._lay.addStretch(1)

    def title(self):
        return self._title

    def sections(self):
        return list(self._sections)

    def _shortcuts(self):
        return []

    def addSection(self, title, numRow=3, maxCols=None):
        section = QModernSection(title, numRow, maxCols)
        stretch_at = self._lay.count() - 1
        if self._sections:
            sep = QtWidgets.QFrame()
            sep.setObjectName("MUIPanelSep")
            sep.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            sep.setVisible(self._mode != "vertical")
            section._sep = sep
            self._lay.insertWidget(stretch_at, sep)
            stretch_at += 1
        self._lay.insertWidget(stretch_at, section)
        self._sections.append(section)
        section.setMode(self._mode)
        return section

    def removeSection(self, section):
        if section not in self._sections:
            return
        self._sections.remove(section)
        for w in (getattr(section, "_sep", None), section):
            if w is not None:
                self._lay.removeWidget(w)
                w.deleteLater()
        # the new first panel must not start with a separator
        if self._sections and getattr(self._sections[0], "_sep", None) is not None:
            sep = self._sections[0]._sep
            self._lay.removeWidget(sep)
            sep.deleteLater()
            self._sections[0]._sep = None

    def setMode(self, mode):
        self._mode = mode
        vertical = mode == "vertical"
        self._lay.setDirection(QtWidgets.QBoxLayout.Direction.TopToBottom if vertical
                               else QtWidgets.QBoxLayout.Direction.LeftToRight)
        self._lay.setSpacing(4 if vertical else 2)
        if vertical:
            self._lay.setContentsMargins(6, 6, 6, 6)
        else:
            self._lay.setContentsMargins(6, 2 if mode == "full" else 1, 6, 1)
        for s in self._sections:
            sep = getattr(s, "_sep", None)
            if sep is not None:
                sep.setVisible(not vertical)
            s.setMode(mode)

    def mode(self):
        return self._mode

    def clear(self):
        while self._lay.count() > 1:
            item = self._lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._sections = []


class QModernMenu(QtWidgets.QWidget):
    """Top bar + ribbon.

    Signals:
        workspaceChanged(int)  index into the workspace list (0-based)
    """

    workspaceChanged = QtCore.Signal(int)
    dockRequested = QtCore.Signal(str)   # "top" | "left" | "right" | "float"

    def __init__(self, icon, project):
        super().__init__()
        self.setObjectName("MUIRibbonRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.ClickFocus)
        self._tabs = []
        self._changing = False
        self._fullH = 110
        self._ribbonMode = "full"
        self._autoHide = False
        self._pinnedH = 0
        self._misses = 0
        try:
            import FreeCAD
            self._param = FreeCAD.ParamGet("User parameter:BaseApp/ModernUI")
        except Exception:
            self._param = None
        self._QFileMenu = QFileMenu()

        # --- top bar -------------------------------------------------------
        bar = QtWidgets.QWidget()
        bar.setObjectName("MUIBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)

        self._appBtn = QtWidgets.QToolButton()
        self._appBtn.setObjectName("MUIAppButton")
        self._appBtn.setIcon(icon)
        self._appBtn.setIconSize(QtCore.QSize(20, 20))
        self._appBtn.setText("File")
        self._appBtn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._appBtn.setToolTip("File, recent documents and Modern UI Remix settings")
        self._appBtn.clicked.connect(self._showFileMenu)

        lbl = self._wsLabel = QtWidgets.QLabel("WORKSPACE")
        lbl.setObjectName("MUIWorkspaceLabel")

        self._combo = QtWidgets.QComboBox()
        self._combo.setObjectName("MUIWorkspace")
        self._combo.setIconSize(QtCore.QSize(18, 18))
        self._combo.setMaxVisibleItems(24)
        self._combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._combo.setToolTip("Switch workbench")
        self._combo.currentIndexChanged.connect(self._comboChanged)

        self._search = QtWidgets.QLineEdit()
        self._search.setObjectName("MUISearch")
        self._search.setPlaceholderText("Search commands…")
        self._search.setClearButtonEnabled(True)
        self._search.setToolTip("Type a command name, press Enter to run it")
        self._searchModel = QtGui.QStandardItemModel(self)
        comp = QtWidgets.QCompleter(self._searchModel, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCompletionMode(QtWidgets.QCompleter.CompletionMode.PopupCompletion)
        comp.setMaxVisibleItems(14)
        comp.activated[QtCore.QModelIndex].connect(self._runCompletion)
        self._completer = comp
        self._search.setCompleter(comp)
        self._search.returnPressed.connect(self._runTyped)

        self._minBtn = QtWidgets.QToolButton()
        self._minBtn.setObjectName("MUIIconButton")
        self._minBtn.setArrowType(Qt.UpArrow)
        self._minBtn.setAutoRaise(True)
        self._minBtn.setToolTip("Collapse the ribbon")
        self._minBtn.clicked.connect(self.toggleCollapsed)

        # dock position: top / beside the tree view / right / floating
        self._dockBtn = QtWidgets.QToolButton()
        self._dockBtn.setObjectName("MUIIconButton")
        self._dockBtn.setText("⋮")
        self._dockBtn.setAutoRaise(True)
        self._dockBtn.setToolTip("Ribbon position")
        self._dockBtn.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        dm = QtWidgets.QMenu(self._dockBtn)
        for label, where in (("Dock at top", "top"),
                             ("Dock beside the tree view", "left"),
                             ("Dock on the right", "right"),
                             ("Float", "float")):
            a = dm.addAction(label)
            a.triggered.connect(lambda _=False, w=where: self.dockRequested.emit(w))
        dm.addSeparator()
        import FreeCAD
        prefs = FreeCAD.ParamGet("User parameter:BaseApp/ModernUI")
        self._clipAct = dm.addAction("Open Clipping with each 3D view")
        self._clipAct.setCheckable(True)
        self._clipAct.setChecked(prefs.GetBool("ClippingAtStartup", False))
        self._clipAct.toggled.connect(lambda on: prefs.SetBool("ClippingAtStartup", on))
        dm.addSeparator()
        self._layoutAct = dm.addAction("Save this layout as the default")
        self._layoutAct.setToolTip("Window size and position, dock widths and which "
                                   "panels stay open: restored every time FreeCAD starts")
        self._layoutAct.triggered.connect(lambda: __import__("FCBinding").saveLayout())
        self._dockBtn.setMenu(dm)
        self._dockBtn.setStyleSheet("QToolButton::menu-indicator { image: none; width: 0; }")

        self._vertical = False
        self._bar = bar
        self._layoutBar()

        # --- ribbon --------------------------------------------------------
        self._stack = QtWidgets.QStackedWidget()
        self._stack.setObjectName("MUIRibbon")
        self._stack.setAttribute(Qt.WA_StyledBackground, True)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(bar)
        lay.addWidget(self._stack, 1)
        self._bar = bar
        self._stack.setMinimumHeight(0)

        # slide-out panel used in auto-hide mode (a child, so it inherits
        # the ribbon stylesheet, but a frameless tool window on top)
        self._peek = QtWidgets.QFrame(self, Qt.Tool | Qt.FramelessWindowHint
                                      | Qt.WindowDoesNotAcceptFocus)
        self._peek.setObjectName("MUIRibbonRoot")
        self._peek.setAttribute(Qt.WA_StyledBackground, True)
        self._peek.setAttribute(Qt.WA_ShowWithoutActivating, True)
        pl = QtWidgets.QVBoxLayout(self._peek)
        pl.setContentsMargins(0, 0, 0, 0)
        self._peek.hide()
        self._peekTimer = QtCore.QTimer(self)
        self._peekTimer.setInterval(150)
        self._peekTimer.timeout.connect(self._checkPeek)
        bar.installEventFilter(self)

        self.applyTheme()
        if self._param is not None and self._param.GetString("AutoHide", "Off") == "On":
            QtCore.QTimer.singleShot(0, lambda: self.setAutoHide(True, save=False))

    # ---- theme ------------------------------------------------------------
    _themeTokens = None
    _theming = False

    def applyTheme(self, force=False):
        """Restyle only when the light/dark choice actually changes.

        setStyleSheet itself posts a PaletteChange, so an unguarded
        re-apply from changeEvent recurses until Python crashes.
        """
        if self._theming:
            return
        t = theme.tokens(QtWidgets.QApplication.instance())
        if t == self._themeTokens and not force:
            return
        self._theming = True
        try:
            self._themeTokens = t
            self.setStyleSheet(theme.stylesheet(t))
            # The dropdown list is a separate popup window; FreeCAD's
            # application stylesheet can win there, so pin its colours
            # on the view itself as well.
            view = self._combo.view()
            view.setStyleSheet(
                "QAbstractItemView {{ background: {field}; color: {text}; border: 1px solid {border};"
                " outline: 0; padding: 4px; }}"
                "QAbstractItemView::item {{ color: {text}; background: transparent; min-height: 24px;"
                " padding: 2px 6px; border-radius: 4px; }}"
                "QAbstractItemView::item:hover, QAbstractItemView::item:selected"
                " {{ background: {hover}; color: {text}; }}".format(**t))
            pal = view.palette()
            pal.setColor(QtGui.QPalette.ColorRole.Base, QtGui.QColor(t["field"]))
            pal.setColor(QtGui.QPalette.ColorRole.Text, QtGui.QColor(t["text"]))
            pal.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor(t["hover"]))
            pal.setColor(QtGui.QPalette.ColorRole.HighlightedText, QtGui.QColor(t["text"]))
            view.setPalette(pal)
            theme.CURRENT = t
            css = theme.menu_css(t)
            self._completer.popup().setStyleSheet(css)
            for m in self.findChildren(QtWidgets.QMenu):
                m.setStyleSheet(css)
        finally:
            self._theming = False

    def changeEvent(self, ev):
        if ev.type() == QtCore.QEvent.Type.PaletteChange and not self._theming:
            self.applyTheme()
        super().changeEvent(ev)

    # ---- workspaces -------------------------------------------------------
    def addTab(self, icon, title):
        tab = QModernTab(title)
        self._tabs.append(tab)
        scrl = QtWidgets.QScrollArea()
        scrl.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        v = getattr(self, "_vertical", False)
        scrl.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if v else Qt.ScrollBarAlwaysOff)
        scrl.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff if v else Qt.ScrollBarAsNeeded)
        scrl.setWidgetResizable(True)
        scrl.setWidget(tab)
        # the viewport knows its real width; re-decide columns/stacking there
        scrl.viewport().installEventFilter(self)
        scrl.viewport().setProperty("mui_page", True)
        if self._ribbonMode in ("strip", "vertical"):
            tab.setMode(self._ribbonMode)
        self._stack.addWidget(scrl)
        self._changing = True
        self._combo.addItem(icon, title)
        self._changing = False
        return tab

    def tabs(self):
        return list(self._tabs)

    def currentIndex(self):
        return self._combo.currentIndex()

    def currentTitle(self):
        return self._combo.currentText()

    def currentTab(self):
        i = self._combo.currentIndex()
        return self._tabs[i] if 0 <= i < len(self._tabs) else None

    def indexOf(self, title):
        return self._combo.findText(title)

    def setCurrentIndex(self, index, emit=True):
        """Show a workspace. emit=False syncs the UI without re-activating."""
        if index < 0 or index >= len(self._tabs):
            return
        self._changing = not emit
        self._combo.setCurrentIndex(index)
        self._stack.setCurrentIndex(index)
        self._changing = False

    def _comboChanged(self, index):
        if index < 0:
            return
        self._stack.setCurrentIndex(index)
        if not self._changing:
            self.workspaceChanged.emit(index)

    # ---- file menu --------------------------------------------------------
    def fileMenu(self):
        return self._QFileMenu

    def setFileMenu(self, menu):
        self._QFileMenu = menu

    def _showFileMenu(self):
        if self._QFileMenu is not None:
            self._QFileMenu.exec(self._appBtn.mapToGlobal(QtCore.QPoint(0, self._appBtn.height())))

    # ---- orientation (docked at top vs. beside the tree view) -------------
    def _layoutBar(self):
        """Horizontal: one row.  Vertical: File + buttons / workspace / search."""
        bar = self._bar
        old = bar.layout()
        if old is not None:
            while old.count():
                old.takeAt(0)
            QtWidgets.QWidget().setLayout(old)      # detach and discard
        for w in (self._combo, self._search):
            w.setProperty("mui_vertical", "true" if self._vertical else "false")
            w.style().unpolish(w)
            w.style().polish(w)
        self._appBtn.setMinimumWidth(self._appBtn.sizeHint().width())
        g = QtWidgets.QGridLayout(bar)
        g.setContentsMargins(6, 3, 6, 3)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(4)
        if not self._vertical:
            g.addWidget(self._appBtn, 0, 0)
            g.addWidget(self._wsLabel, 0, 1)
            g.addWidget(self._combo, 0, 2)
            g.setColumnStretch(3, 1)
            g.addWidget(self._search, 0, 4)
            g.addWidget(self._dockBtn, 0, 5)
            g.addWidget(self._minBtn, 0, 6)
            self._wsLabel.show()
            self._minBtn.show()
            self._search.setMinimumWidth(220)
            self._combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        else:
            g.addWidget(self._appBtn, 0, 0)
            g.setColumnStretch(1, 1)
            g.addWidget(self._dockBtn, 0, 2)
            g.addWidget(self._combo, 1, 0, 1, 3)
            g.addWidget(self._search, 2, 0, 1, 3)
            self._wsLabel.hide()
            self._minBtn.hide()                       # auto-hide is for the top
            self._search.setMinimumWidth(0)
            self._combo.setSizeAdjustPolicy(
                QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self._combo.setMinimumContentsLength(8)

    def isVertical(self):
        return self._vertical

    def setVertical(self, vertical):
        """Lay the ribbon out for a side dock (True) or the top (False)."""
        vertical = bool(vertical)
        if vertical == self._vertical:
            return
        if vertical and self._autoHide:
            self.setAutoHide(False, save=False)
        self._vertical = vertical
        self._layoutBar()
        for i in range(self._stack.count()):
            scrl = self._stack.widget(i)
            scrl.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if vertical else Qt.ScrollBarAlwaysOff)
            scrl.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff if vertical else Qt.ScrollBarAsNeeded)
        self._ribbonMode = None
        self._stack.setVisible(True)
        self._updateMode()
        self.updateGeometry()

    # ---- height: full -> strip -> bar only ----------------------------------
    def minimumSizeHint(self):
        if self._vertical:
            # widest panel header + margins + the vertical scrollbar
            return QtCore.QSize(170, self._bar.sizeHint().height() + 40)
        # Let the dock handle shrink right down to the top bar.
        return QtCore.QSize(200, self._bar.sizeHint().height())

    def sizeHint(self):
        if self._vertical:
            return QtCore.QSize(VERTICAL_WIDTH, 600)
        # Ask for the full layout so the dock opens with full panels.
        h = self._bar.sizeHint().height()
        if not self._autoHide:
            h += self._fullHeight()
        return QtCore.QSize(800, h)

    def _fullHeight(self):
        """Ribbon height needed by the full layout (measured, then cached)."""
        tab = self.currentTab()
        if tab is not None and tab.mode() == "full" and tab.sections():
            h = tab.sizeHint().height()
            if h > self._fullH:
                self._fullH = h
        return self._fullH

    def ribbonMode(self):
        return self._ribbonMode

    def _setRibbonMode(self, mode):
        if mode == self._ribbonMode:
            return
        self._ribbonMode = mode
        for tab in self._tabs:
            tab.setMode(mode if mode in ("strip", "vertical") else "full")
        if not self._autoHide:
            self._stack.setVisible(mode != "bar")
        self._refit()
        # the stack gets its final height after this resize pass
        QtCore.QTimer.singleShot(0, self._refit)

    def _refit(self):
        """Re-fit each page to its scroll viewport.

        QScrollArea doesn't re-run the page layout after panels swap their
        grids, so pages kept the full-mode height and strip tiles were laid
        out below the visible area.
        """
        for i in range(self._stack.count()):
            scrl = self._stack.widget(i)
            page = scrl.widget()
            if page is None:
                continue
            page.layout().invalidate()
            page.layout().activate()
            vp = scrl.viewport().size()
            hint = page.minimumSizeHint()
            if self._vertical:
                self._fitSide(scrl.viewport())
                # Let the scroll area size the page itself: it accounts for
                # its own scrollbar and the wrapping (height-for-width)
                # layout. Sizing it by hand left the page too wide once the
                # scrollbar appeared.
                page.updateGeometry()
                scrl.setWidgetResizable(True)
            else:
                page.resize(max(vp.width(), hint.width()), max(vp.height(), hint.height()))

    def _updateMode(self):
        if self._vertical:
            self._setRibbonMode("vertical")
            self._refit()
            return
        if self._autoHide:
            self._setRibbonMode("full")
            return
        avail = self.height() - self._bar.sizeHint().height()
        if avail >= self._fullHeight() - 8:
            self._setRibbonMode("full")
        elif avail >= STRIP_HEIGHT - 6:
            self._setRibbonMode("strip")
        else:
            self._setRibbonMode("bar")

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._updateMode()

    # ---- auto-hide (slide-out ribbon) -----------------------------------
    def _dock(self):
        p = self.parentWidget()
        return p if isinstance(p, QtWidgets.QDockWidget) else None

    def isAutoHide(self):
        return self._autoHide

    def toggleCollapsed(self):
        """Pin button: switch auto-hide on/off (kept name for old callers)."""
        self.setAutoHide(not self._autoHide)

    def isCollapsed(self):
        return self._autoHide

    def setAutoHide(self, on, save=True):
        on = bool(on)
        if save and self._param is not None:
            self._param.SetString("AutoHide", "On" if on else "Off")
        if on == self._autoHide:
            return
        dock = self._dock()
        barH = self._bar.sizeHint().height()
        if on:
            if self.height() > barH + 8:
                self._pinnedH = self.height()
            self._autoHide = True
            self._setRibbonMode("full")
            # move the ribbon into the slide-out panel
            self.layout().removeWidget(self._stack)
            self._peek.layout().addWidget(self._stack)
            self._stack.setVisible(True)
            if dock is not None:
                dock.setMaximumHeight(barH + (dock.height() - self.height()))
        else:
            self._hidePeek()
            self._autoHide = False
            self._peek.layout().removeWidget(self._stack)
            self.layout().addWidget(self._stack, 1)
            self._stack.setVisible(True)
            if dock is not None:
                dock.setMaximumHeight(16777215)
                mw = dock.parentWidget()
                if isinstance(mw, QtWidgets.QMainWindow):
                    mw.resizeDocks([dock], [max(self._pinnedH, barH + self._fullHeight())],
                                   Qt.Vertical)
            self._updateMode()
        self._minBtn.setArrowType(Qt.DownArrow if on else Qt.UpArrow)
        self._minBtn.setToolTip(
            "Keep the ribbon open" if on else
            "Auto-hide the ribbon (it slides out when you hover the top bar)")

    def _fitSide(self, viewport):
        """Side layout: choose columns and tile/icon arrangement for a width."""
        scrl = viewport.parentWidget()
        page = scrl.widget() if isinstance(scrl, QtWidgets.QScrollArea) else None
        if page is None or not hasattr(page, "sections"):
            return
        cols = 2 if viewport.width() >= TILE_MIN_2COL else 1
        for s in page.sections():
            s.setColumns(cols)       # each block arranges itself (resizeEvent)

    def eventFilter(self, obj, ev):
        if (self._vertical and ev.type() == QtCore.QEvent.Type.Resize
                and obj.property("mui_page")):
            self._fitSide(obj)
            return False
        if obj is self._bar and self._autoHide:
            if ev.type() == QtCore.QEvent.Type.Enter:
                QtCore.QTimer.singleShot(180, self._maybeShowPeek)
        return super().eventFilter(obj, ev)

    def _cursorOver(self, w):
        if w is None or not w.isVisible():
            return False
        r = QtCore.QRect(w.mapToGlobal(QtCore.QPoint(0, 0)), w.size()).adjusted(-4, -4, 4, 4)
        return r.contains(QtGui.QCursor.pos())

    def _maybeShowPeek(self):
        if self._autoHide and self._cursorOver(self._bar):
            self.showPeek()

    def showPeek(self):
        """Slide the ribbon out over the 3D view, under the top bar."""
        if not self._autoHide:
            return
        self._setRibbonMode("full")
        top = self._bar.mapToGlobal(QtCore.QPoint(0, self._bar.height()))
        self._peek.setGeometry(top.x(), top.y(), self._bar.width(), self._fullHeight() + 2)
        self._peek.show()
        self._peek.raise_()
        self._misses = 0
        self._peekTimer.start()

    def _hidePeek(self):
        self._peekTimer.stop()
        self._peek.hide()

    def isPeeking(self):
        return self._peek.isVisible()

    def _checkPeek(self):
        busy = QtWidgets.QApplication.activePopupWidget() is not None
        if busy or self._cursorOver(self._peek) or self._cursorOver(self._bar):
            self._misses = 0
            return
        self._misses += 1
        if self._misses >= 3:            # ~0.45 s after the mouse leaves
            self._hidePeek()

    # ---- command search ---------------------------------------------------
    def setSearchActions(self, actions):
        """actions: iterable of (label, QAction)."""
        self._searchModel.clear()
        seen = set()
        for label, act in actions:
            key = label.lower()
            if not label or key in seen:
                continue
            seen.add(key)
            it = QtGui.QStandardItem(act.icon(), label)
            it.setData(act, Qt.UserRole)
            it.setToolTip(act.statusTip() or label)
            self._searchModel.appendRow(it)
        self._searchModel.sort(0)

    def _runCompletion(self, index):
        act = self._completer.completionModel().data(index, Qt.UserRole)
        self._fire(act)

    def _runTyped(self):
        text = self._search.text().strip().lower()
        if not text:
            return
        hits = self._searchModel.match(self._searchModel.index(0, 0), Qt.DisplayRole,
                                       text, 1, Qt.MatchContains)
        if hits:
            self._fire(hits[0].data(Qt.UserRole))

    def _fire(self, act):
        self._search.clear()
        self._search.clearFocus()
        if act is not None:
            try:
                if act.isEnabled():
                    act.trigger()
            except RuntimeError:
                pass
