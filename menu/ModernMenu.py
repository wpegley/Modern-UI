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
            self.setVisible(a.isVisible())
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


class QModernSection(QtWidgets.QWidget):
    """A ribbon panel: tiles on top, a caption dropdown underneath."""

    def __init__(self, title, numRow=3):
        super().__init__()
        self.setObjectName("MUIPanel")
        self._rows = max(2, int(numRow))
        self._title = title
        self._actions = []
        self._large = 0
        self._col = 0
        self._row = 0
        self._shortcuts = []

        self._grid = QtWidgets.QGridLayout()
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(2)
        self._grid.setVerticalSpacing(1)

        self._menu = QtWidgets.QMenu(self)
        self._menu.setObjectName("MUIMenu")
        self._menu.setToolTipsVisible(True)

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

    def title(self):
        return self._title

    def setTitle(self, title):
        self._title = title
        self._caption.setText(title.upper() + "  ▾")

    def actions_(self):
        return list(self._actions)

    def addAction(self, action, menu=None, large=None):
        """Add a command. Returns the tile, or None when it overflowed."""
        self._actions.append(action)
        self._menu.addAction(action)
        if large is None:
            large = self._large < MAX_LARGE
        if large:
            if self._row:
                self._col += 1
                self._row = 0
            btn = RibbonButton(action, True, menu)
            self._grid.addWidget(btn, 0, self._col, self._rows, 1)
            self._large += 1
            self._col += 1
            return btn
        small_cols = self._col - self._large
        if small_cols >= MAX_SMALL_COLS:
            return None                     # reachable from the caption menu
        btn = RibbonButton(action, False, menu)
        self._grid.addWidget(btn, self._row, self._col, Qt.AlignLeft | Qt.AlignTop)
        self._row += 1
        if self._row == self._rows:
            self._row = 0
            self._col += 1
        return btn

    def addSeparator(self):
        self._menu.addSeparator()

    def overflowCount(self):
        shown = self._grid.count()
        return len(self._actions) - shown


class QModernTab(QtWidgets.QWidget):
    """The panels of one workspace (workbench)."""

    _shortcutAdded = QtCore.Signal()

    def __init__(self, title):
        super().__init__()
        self._title = title
        self._sections = []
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

    def addSection(self, title, numRow=3):
        section = QModernSection(title, numRow)
        stretch_at = self._lay.count() - 1
        if self._sections:
            sep = QtWidgets.QFrame()
            sep.setObjectName("MUIPanelSep")
            sep.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            self._lay.insertWidget(stretch_at, sep)
            stretch_at += 1
        self._lay.insertWidget(stretch_at, section)
        self._sections.append(section)
        return section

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

    def __init__(self, icon, project):
        super().__init__()
        self.setObjectName("MUIRibbonRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.ClickFocus)
        self._tabs = []
        self._changing = False
        self._collapsed = False
        self._QFileMenu = QFileMenu()

        # --- top bar -------------------------------------------------------
        bar = QtWidgets.QWidget()
        bar.setObjectName("MUIBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        barLay = QtWidgets.QHBoxLayout(bar)
        barLay.setContentsMargins(6, 4, 6, 4)
        barLay.setSpacing(8)

        self._appBtn = QtWidgets.QToolButton()
        self._appBtn.setObjectName("MUIAppButton")
        self._appBtn.setIcon(icon)
        self._appBtn.setIconSize(QtCore.QSize(20, 20))
        self._appBtn.setText("File")
        self._appBtn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._appBtn.setToolTip("File, recent documents and Modern UI settings")
        self._appBtn.clicked.connect(self._showFileMenu)
        barLay.addWidget(self._appBtn)

        lbl = QtWidgets.QLabel("WORKSPACE")
        lbl.setObjectName("MUIWorkspaceLabel")
        barLay.addWidget(lbl)

        self._combo = QtWidgets.QComboBox()
        self._combo.setObjectName("MUIWorkspace")
        self._combo.setIconSize(QtCore.QSize(18, 18))
        self._combo.setMaxVisibleItems(24)
        self._combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._combo.setToolTip("Switch workbench")
        self._combo.currentIndexChanged.connect(self._comboChanged)
        barLay.addWidget(self._combo)

        barLay.addStretch(1)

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
        barLay.addWidget(self._search)

        self._minBtn = QtWidgets.QToolButton()
        self._minBtn.setObjectName("MUIIconButton")
        self._minBtn.setArrowType(Qt.UpArrow)
        self._minBtn.setAutoRaise(True)
        self._minBtn.setToolTip("Collapse the ribbon")
        self._minBtn.clicked.connect(self.toggleCollapsed)
        barLay.addWidget(self._minBtn)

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

        self.applyTheme()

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
        if t is self._themeTokens and not force:
            return
        self._theming = True
        try:
            self._themeTokens = t
            self.setStyleSheet(theme.stylesheet(t))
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
        scrl.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scrl.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scrl.setWidgetResizable(True)
        scrl.setWidget(tab)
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

    # ---- collapse ---------------------------------------------------------
    def toggleCollapsed(self):
        self._collapsed = not self._collapsed
        self._stack.setVisible(not self._collapsed)
        self._minBtn.setArrowType(Qt.DownArrow if self._collapsed else Qt.UpArrow)
        self._minBtn.setToolTip("Expand the ribbon" if self._collapsed else "Collapse the ribbon")

    def isCollapsed(self):
        return self._collapsed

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
