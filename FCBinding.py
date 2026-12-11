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

    def __init__(self):
        super(MenuDock, self).__init__(mw, QtCore.Qt.FramelessWindowHint)
        self.setObjectName("Modern Menu")
        self.setWindowTitle("Modern Menu")
        self.setTitleBarWidget(QtWidgets.QWidget())
        self.setWidget(ModernMenu())
        self.setMinimumHeight(0)
        sp = self.sizePolicy()
        sp.setVerticalPolicy(QtWidgets.QSizePolicy.Ignored)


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
        super(ModernMenu, self).__init__(icon, 'Modern UI')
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
            statusTip='Set Modern Menu Preferences')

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
        for toolbar in workbench.listToolbars():
            if toolbar in self.SKIP_TOOLBARS: continue
            TB = mw.findChildren(QtWidgets.QToolBar, toolbar)
            if not TB: continue
            title = toolbar.replace(tabName + " ", "")
            section = None
            for action in TB[0].actions():
                if action.isSeparator():
                    if section is not None: section.addSeparator()
                    continue
                if not action.text():
                    continue
                if isinstance(action, QtWidgets.QWidgetAction):
                    continue
                if section is None:
                    section = tab.addSection(title, NOR)
                btn = TB[0].widgetForAction(action)
                menu = btn.menu() if isinstance(btn, QtWidgets.QToolButton) else None
                section.addAction(action, menu=menu)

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
            mw.workbenchActivated.disconnect(run)
            if disable: return
            mw.addDockWidget(
                QtCore.Qt.TopDockWidgetArea, MenuDock())
            CollapsDock = p.GetString("CollapsibleDock", "On")
            if CollapsDock == "On": ModernDock.run()
