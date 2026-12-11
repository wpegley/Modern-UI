# ***********************************************************************
# * Modern UI ribbon theme (Fusion/ANSYS-inspired) for FreeCAD 26.3      *
# * LGPL v3, see LICENSE.                                                *
# ***********************************************************************
"""Colour tokens and the stylesheet for the Modern UI ribbon.

The theme follows FreeCAD's own palette: a dark FreeCAD theme gets the
dark tokens, anything else gets the light ones. The stylesheet is set on
the ribbon dock only, so the rest of FreeCAD keeps its own look.
"""

import os
from PySide import QtGui

LIGHT = {
    "bar": "#FFFFFF",        # top strip (app button, workspace, search)
    "ribbon": "#F4F5F7",     # panel area
    "text": "#24292F",
    "caption": "#6E7781",
    "border": "#D8DCE1",
    "hover": "#E4EEF8",
    "pressed": "#CBE0F4",
    "checked": "#D6E9F8",
    "accent": "#0696D7",
    "field": "#FFFFFF",
}

DARK = {
    "bar": "#1F2125",
    "ribbon": "#2A2D32",
    "text": "#E6E8EB",
    "caption": "#9BA3AD",
    "border": "#3B3F46",
    "hover": "#38414D",
    "pressed": "#2C4A66",
    "checked": "#2F4458",
    "accent": "#2EA6E8",
    "field": "#16181B",
}


def tokens(widget=None):
    pal = widget.palette() if widget is not None else QtGui.QGuiApplication.palette()
    dark = pal.color(QtGui.QPalette.ColorRole.Window).lightness() < 128
    return DARK if dark else LIGHT


_ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "Resources", "icons").replace("\\", "/")


def stylesheet(t):
    t = dict(t)
    t["chevron"] = "{}/ChevronDown_{}.svg".format(_ICONS, "dark" if t is DARK or t["bar"] == DARK["bar"] else "light")
    return """
#MUIRibbonRoot {{ background: {ribbon}; }}
#MUIBar {{ background: {bar}; border-bottom: 1px solid {border}; }}
#MUIRibbon {{ background: {ribbon}; border-bottom: 1px solid {border}; }}
#MUIRibbon QScrollArea, #MUIRibbon QScrollArea > QWidget > QWidget {{ background: {ribbon}; border: none; }}

#MUIAppButton {{
    border: none; border-radius: 6px; padding: 3px 6px;
    color: {text}; font-weight: 600;
}}
#MUIAppButton:hover {{ background: {hover}; }}
#MUIAppButton::menu-indicator {{ image: none; width: 0; }}

#MUIWorkspace {{
    color: {text}; background: {field};
    border: 1px solid {border}; border-radius: 6px;
    padding: 3px 28px 3px 8px; min-width: 190px; font-weight: 600;
}}
#MUIWorkspace:hover {{ border-color: {accent}; }}
#MUIWorkspace:focus {{ border-color: {accent}; }}
#MUIWorkspace::drop-down {{ border: none; width: 24px; subcontrol-origin: padding; subcontrol-position: center right; }}
#MUIWorkspace::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
#MUIWorkspace QAbstractItemView {{
    background: {field}; color: {text}; border: 1px solid {border};
    selection-background-color: {hover}; selection-color: {text};
    outline: 0; padding: 4px;
}}
#MUIWorkspaceLabel {{ color: {caption}; font-size: 8pt; letter-spacing: 1px; }}

#MUISearch {{
    color: {text}; background: {field};
    border: 1px solid {border}; border-radius: 13px;
    padding: 3px 10px; min-width: 220px;
}}
#MUISearch:focus {{ border-color: {accent}; }}

#MUIBar QToolButton#MUIIconButton {{
    border: none; border-radius: 6px; padding: 3px; color: {text};
}}
#MUIBar QToolButton#MUIIconButton:hover {{ background: {hover}; }}

#MUIPanel {{ background: transparent; }}
#MUIPanelSep {{ background: {border}; max-width: 1px; min-width: 1px; margin: 6px 2px; }}

#MUIPanel QToolButton {{
    color: {text}; background: transparent;
    border: 1px solid transparent; border-radius: 6px; padding: 2px;
}}
#MUIPanel QToolButton:hover {{ background: {hover}; border-color: {hover}; }}
#MUIPanel QToolButton:pressed {{ background: {pressed}; }}
#MUIPanel QToolButton:checked {{ background: {checked}; border-color: {accent}; }}
#MUIPanel QToolButton:disabled {{ color: {caption}; }}
#MUIPanel QToolButton[mui_large="true"] {{ padding: 4px 2px 2px 2px; }}
#MUIPanel QToolButton::menu-button {{ border: none; width: 12px; }}

#MUIPanel QToolButton#MUICaption {{
    color: {caption}; font-size: 8pt; font-weight: 600;
    letter-spacing: 1px; border-radius: 4px; padding: 1px 6px;
}}
#MUIPanel QToolButton#MUICaption:hover {{ color: {accent}; background: {hover}; }}
#MUIPanel QToolButton#MUICaption::menu-indicator {{ image: none; width: 0; }}

QMenu#MUIMenu {{
    background: {field}; color: {text}; border: 1px solid {border};
    border-radius: 6px; padding: 4px;
}}
QMenu#MUIMenu::item {{ padding: 5px 22px 5px 8px; border-radius: 4px; }}
QMenu#MUIMenu::item:selected {{ background: {hover}; color: {text}; }}
QMenu#MUIMenu::item:disabled {{ color: {caption}; }}
QMenu#MUIMenu::separator {{ height: 1px; background: {border}; margin: 4px 6px; }}
""".format(**t)
