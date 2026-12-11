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
        self._tiles = []
        self._mode = "full"
        self._large = 0
        self._col = 0
        self._row = 0
        self._shortcuts = []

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

    @staticmethod
    def _newGrid():
        g = QtWidgets.QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(2)
        g.setVerticalSpacing(1)
        return g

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
        if not large:
            smalls = len(self._tiles) - self._large
            if smalls >= MAX_SMALL_COLS * self._rows:
                return None                 # reachable from the caption menu
        btn = RibbonButton(action, large, menu)
        if large:
            self._large += 1
        self._tiles.append(btn)
        self._place(btn)
        btn.setCompact(self._mode == "strip")
        return btn

    def _place(self, btn):
        """Put one tile into the grid according to the current mode."""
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
        """'full': tiles + labels + caption.  'strip': one row of icons."""
        if mode == self._mode:
            return
        self._mode = mode
        # A QGridLayout keeps its old row count and minimum heights after
        # takeAt(), which left strip tiles below a 40px ribbon. Build a
        # fresh grid instead.
        outer = self.layout()
        old = self._grid
        while old.count():
            old.takeAt(0)
        outer.removeItem(old)
        old.deleteLater()
        self._grid = self._newGrid()
        outer.insertLayout(0, self._grid, 1)
        self._col = self._row = 0
        for btn in self._tiles:
            btn.setCompact(mode == "strip")
            self._place(btn)
        self._caption.setVisible(mode == "full")
        self.layout().setContentsMargins(4, 2 if mode == "full" else 0, 4, 0)

    def mode(self):
        return self._mode

    def addSeparator(self):
        self._menu.addSeparator()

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
        section.setMode(self._mode)
        return section

    def setMode(self, mode):
        self._mode = mode
        self._lay.setContentsMargins(6, 4 if mode == "full" else 1, 6, 2 if mode == "full" else 1)
        for s in self._sections:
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

    # ---- height: full -> strip -> bar only ----------------------------------
    def minimumSizeHint(self):
        # Let the dock handle shrink right down to the top bar.
        return QtCore.QSize(200, self._bar.sizeHint().height())

    def sizeHint(self):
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
            tab.setMode("strip" if mode == "strip" else "full")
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
            page.resize(max(vp.width(), hint.width()), max(vp.height(), hint.height()))

    def _updateMode(self):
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

    def eventFilter(self, obj, ev):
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
