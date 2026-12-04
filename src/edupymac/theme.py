"""EduPython's window colours: its slate-grey dark style and its light Windows style.

The theme choice is "automatique" (follow macOS), "sombre" or "clair". The colours of
the dark style were measured on EduPython 3 running in a Windows virtual machine.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QGuiApplication, QPalette

from edupymac.icons import ICON_DIR

DARK = {
    "chrome": "#3a474e",  # menu, toolbar, gutter, status bar
    "header": "#2c353a",  # panel title bars, the left strip
    "frame": "#344148",  # bottom tab row, borders
    "divider": "#283237",
    "base": "#1f1f26",  # editor and console background
    "text": "#f0f0f0",
    "muted": "#b9c3c8",
    "disabled": "#7d898f",
    "tab_active": "#273138",
    "hover": "#4a5a62",
    "checked": "#1f2a2f",
    "highlight": "#3d6d8c",
}
LIGHT = {
    "chrome": "#f0f0f0",
    "header": "#e3e3e3",
    "frame": "#d9d9d9",
    "divider": "#c8c8c8",
    "base": "#ffffff",
    "text": "#000000",
    "muted": "#404040",
    "disabled": "#a0a0a0",
    "tab_active": "#ffffff",
    "hover": "#dbe8f5",
    "checked": "#cce4f7",
    "highlight": "#0078d7",
}


def resolve(choice: str) -> str:
    """The theme to draw, sombre or clair: automatique follows the macOS appearance."""
    if choice != "automatique":
        return choice
    dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return "sombre" if dark else "clair"


def colours(name: str) -> dict[str, str]:
    """The colour table of a resolved theme ("sombre" or "clair")."""
    return DARK if name == "sombre" else LIGHT


def palette(name: str) -> QPalette:
    """A Fusion palette in EduPython's colours."""
    c = colours(name)
    p = QPalette()
    R, G = QPalette.ColorRole, QPalette.ColorGroup
    roles = {
        R.Window: c["chrome"],
        R.WindowText: c["text"],
        R.Base: c["base"],
        R.AlternateBase: c["header"],
        R.Text: c["text"],
        R.Button: c["chrome"],
        R.ButtonText: c["text"],
        R.BrightText: "#ffffff",
        R.Highlight: c["highlight"],
        R.HighlightedText: "#ffffff",
        R.ToolTipBase: c["header"],
        R.ToolTipText: c["text"],
        R.PlaceholderText: c["disabled"],
        R.Light: c["hover"],
        R.Midlight: c["frame"],
        R.Mid: c["frame"],
        R.Dark: c["divider"],
        R.Shadow: "#000000",
        R.Link: c["highlight"],
    }
    for role, colour in roles.items():
        p.setColor(role, QColor(colour))
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(G.Disabled, role, QColor(c["disabled"]))
    return p


def stylesheet(name: str) -> str:
    """The window's stylesheet: flat toolbar, EduPython panel title bars and tab rows."""
    c = colours(name)
    close = (ICON_DIR / "Close.svg").as_posix()
    return f"""
QMainWindow::separator {{ background: {c["chrome"]}; width: 5px; height: 5px; }}
QToolBar {{ background: {c["chrome"]}; border: none; spacing: 1px; padding: 1px 2px; }}
QToolBar::separator {{ background: {c["divider"]}; width: 1px; margin: 4px 4px; }}
QToolBar QToolButton {{ border: 1px solid transparent; border-radius: 2px; padding: 2px; }}
QToolBar QToolButton:hover {{ background: {c["hover"]}; }}
QToolBar QToolButton:checked {{ background: {c["checked"]}; }}
QToolBar QLabel {{ color: {c["text"]}; padding: 0 4px; }}
QWidget#panel_title {{ background: {c["header"]}; }}
QWidget#panel_title QLabel {{ color: {c["text"]}; padding-left: 4px; }}
QWidget#panel_title QToolButton {{ border: none; padding: 0; }}
QWidget#panel_title QToolButton:hover {{ background: {c["hover"]}; }}
QMainWindow > QTabBar {{ background: {c["frame"]}; qproperty-drawBase: 0; }}
QMainWindow > QTabBar::tab {{ background: {c["frame"]}; color: {c["muted"]};
    border: 1px solid transparent; padding: 3px 6px; margin: 0; }}
QMainWindow > QTabBar::tab:selected {{ background: {c["tab_active"]}; color: {c["text"]};
    border-color: {c["divider"]}; }}
QMainWindow > QTabBar::tab:hover:!selected {{ color: {c["text"]}; }}
QTabWidget#editor_tabs::pane {{ border: 1px solid {c["frame"]}; }}
QTabWidget#editor_tabs > QTabBar {{ qproperty-drawBase: 0; }}
QTabWidget#editor_tabs > QTabBar::tab {{ background: {c["chrome"]}; color: {c["muted"]};
    border: none; padding: 5px 8px; }}
QTabWidget#editor_tabs > QTabBar::tab:selected {{ background: {c["tab_active"]};
    color: {c["text"]}; }}
QTabWidget#editor_tabs > QTabBar::close-button {{ image: url("{close}");
    subcontrol-position: right; margin-left: 4px; }}
QTabWidget#editor_tabs > QTabBar::close-button:hover {{ background: {c["hover"]}; }}
QStatusBar {{ background: {c["chrome"]}; color: {c["text"]}; }}
QStatusBar::item {{ border: none; }}
QStatusBar QLabel {{ color: {c["text"]}; border-left: 1px solid {c["divider"]};
    padding: 0 12px; }}
QToolBar#side_strip {{ background: {c["chrome"]}; padding: 2px 1px; }}
QToolBar#side_strip QToolButton {{ border: 1px solid transparent; }}
QToolBar#side_strip QToolButton:checked {{ border-color: {c["frame"]};
    background: {c["header"]}; }}
"""
