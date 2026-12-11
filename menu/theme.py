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
    "card": "#FFFFFF",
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
    "card": "#33373E",
}


def _param(path):
    try:
        import FreeCAD
        return FreeCAD.ParamGet("User parameter:BaseApp/" + path)
    except Exception:
        return None


def _sampled_background():
    """The colour FreeCAD actually paints, stylesheet included.

    QPalette is not enough: FreeCAD themes are stylesheets, and with
    'FreeCAD Dark' the palette still reports a light window colour.
    """
    try:
        import FreeCADGui
        mw = FreeCADGui.getMainWindow()
        bar = mw.menuBar()
        if bar.isVisible() and bar.width() > 20:
            img = bar.grab().toImage()
            return img.pixelColor(img.width() - 4, img.height() // 2)
    except Exception:
        pass
    return None


def is_dark():
    """Decide light/dark the way the user sees FreeCAD.

    1. Modern UI preference 'Theme' (Auto / Light / Dark)
    2. FreeCAD's theme name (Preferences > General > Theme)
    3. A pixel of FreeCAD's own menu bar
    4. Qt palette
    """
    p = _param("ModernUI")
    choice = p.GetString("Theme", "Auto") if p else "Auto"
    if choice in ("Light", "Dark"):
        return choice == "Dark"
    mwp = _param("Preferences/MainWindow")
    name = (mwp.GetString("Theme", "") if mwp else "").lower()
    if "dark" in name:
        return True
    if "light" in name:
        return False
    c = _sampled_background()
    if c is not None:
        return c.lightness() < 128
    pal = QtGui.QGuiApplication.palette()
    return pal.color(QtGui.QPalette.ColorRole.Window).lightness() < 128


def accent():
    """FreeCAD's theme accent colour (Preferences > General), if set."""
    p = _param("Preferences/Themes")
    try:
        v = p.GetUnsigned("ThemeAccentColor1", 0) if p else 0
    except Exception:
        v = 0
    if not v:
        return None
    return "#{:02X}{:02X}{:02X}".format((v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255)


def tokens(widget=None):
    t = dict(DARK if is_dark() else LIGHT)
    a = accent()
    if a:
        t["accent"] = a
    return t


_ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "Resources", "icons").replace("\\", "/")


CURRENT = None   # tokens last applied; popups created later read this


def menu_css(t):
    """Stylesheet set directly on popup menus (they're top-level windows,
    so FreeCAD's application stylesheet would otherwise win)."""
    return (
        "QMenu {{ background: {field}; color: {text}; border: 1px solid {border};"
        " border-radius: 6px; padding: 4px; }}"
        "QMenu::item {{ color: {text}; padding: 5px 22px 5px 8px; border-radius: 4px; background: transparent; }}"
        "QMenu::item:selected {{ background: {hover}; color: {text}; }}"
        "QMenu::item:disabled {{ color: {caption}; }}"
        "QMenu::separator {{ height: 1px; background: {border}; margin: 4px 6px; }}"
        "QAbstractItemView {{ background: {field}; color: {text}; border: 1px solid {border}; outline: 0; }}"
        "QAbstractItemView::item {{ color: {text}; padding: 3px 6px; }}"
        "QAbstractItemView::item:selected, QAbstractItemView::item:hover {{ background: {hover}; color: {text}; }}"
    ).format(**t)


def stylesheet(t):
    t = dict(t)
    t["chevron"] = "{}/ChevronDown_{}.svg".format(_ICONS, "dark" if t["bar"] == DARK["bar"] else "light")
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
#MUIWorkspace[mui_vertical="true"] {{ min-width: 0px; }}
#MUISearch[mui_vertical="true"] {{ min-width: 0px; }}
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

#MUIPanel QToolButton#MUIFlyTile {{
    color: {text}; background: {card};
    border: 1px solid {border}; border-radius: 7px;
    padding: 2px 8px; text-align: left;
}}
#MUIPanel QToolButton#MUIFlyTile:hover {{ border-color: {accent}; background: {hover}; }}
#MUIPanel QToolButton#MUIFlyTile:pressed {{ background: {pressed}; }}
#MUIPanel QToolButton#MUIFlyTile:checked {{ border-color: {accent}; background: {checked}; }}
#MUIPanel QToolButton#MUIFlyTile::menu-indicator {{ image: none; width: 0; }}
#MUIPanel QToolButton#MUICaption[mui_vertical="true"] {{
    color: {text}; font-size: 8pt; font-weight: 700; letter-spacing: 1px;
    text-align: left; padding: 3px 8px; border-radius: 0;
    border: none; border-left: 3px solid {accent}; background: transparent;
}}
#MUIPanel QToolButton#MUICaption[mui_vertical="true"]:hover {{ background: {hover}; color: {accent}; }}
#MUIPanel QToolButton#MUICaption {{
    color: {caption}; font-size: 8pt; font-weight: 600;
    letter-spacing: 1px; border-radius: 4px; padding: 0px 6px;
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
