"""Line icons for the toolbar and panels, drawn in the palette's text colour.

One consistent set, so the toolbar reads the same in light and dark mode. Run is
green and Stop is red, as in EduPython ("un bouton qui peut sauver la vie").
"""

from PyQt6.QtCore import QByteArray, QEvent, Qt
from PyQt6.QtGui import QGuiApplication, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

GREEN = "#34c759"
RED = "#ff3b30"
# Events after which icons must be redrawn (the system switched light/dark).
PALETTE_EVENTS = (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange)

_HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
)
_FILL = 'fill="currentColor" stroke="none"'

PATHS: dict[str, str] = {
    "new": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/>'
    '<path d="M14 3v5h5M12 11v6M9 14h6"/>',
    "open": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "save": '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5"/>'
    '<path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    "run": f'<path {_FILL} d="M7 4.6v14.8a1 1 0 0 0 1.5.86l12.2-7.4a1 1 0 0 0 0-1.72'
    'L8.5 3.74A1 1 0 0 0 7 4.6z"/>',
    "run_selection": '<path d="M4 6h11M4 11h7M4 16h5"/>'
    f'<path {_FILL} d="M14 12.6v7.8a.6.6 0 0 0 .9.5l6.3-3.9a.6.6 0 0 0 0-1l-6.3-3.9'
    'a.6.6 0 0 0-.9.5z"/>',
    "stop": f'<rect {_FILL} x="6" y="6" width="12" height="12" rx="2.5"/>',
    "restart": '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3.5 8.5"/><path d="M3.5 3.5v5h5"/>',
    "debug": '<rect x="8" y="8" width="8" height="12" rx="4"/>'
    '<path d="M9.5 8a2.5 2.5 0 0 1 5 0M12 12v8M8 13H4M20 13h-4M8 17.5H5M19 17.5h-3'
    'M9 9 6.5 6.5M15 9l2.5-2.5"/>',
    "reset_layout": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M9 14h12"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "home": '<path d="M4 11 12 4l8 7"/><path d="M6 9.5V20h12V9.5"/>',
}
_COLOURS = {"run": GREEN, "run_selection": GREEN, "stop": RED}
_SIZES = (16, 20, 32, 40, 64)


def svg(name: str, colour: str) -> str:
    """The SVG source of icon ``name`` in ``colour``."""
    return (_HEAD + PATHS[name] + "</svg>").replace("currentColor", colour)


def _pixmap(source: str, size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(source.encode())).render(painter)
    painter.end()
    return pixmap


def icon(name: str, palette: QPalette | None = None) -> QIcon:
    """Icon ``name`` in the text colour; disabled icons use the disabled colour.

    The default is the application palette: a widget with a stylesheet keeps its palette
    frozen, while the application's follows the system's light/dark switch.
    """
    palette = palette if palette is not None else QGuiApplication.palette()
    result = QIcon()
    role = QPalette.ColorRole.WindowText
    for mode, group in (
        (QIcon.Mode.Normal, QPalette.ColorGroup.Active),
        (QIcon.Mode.Disabled, QPalette.ColorGroup.Disabled),
    ):
        colour = palette.color(group, role).name()
        if mode is QIcon.Mode.Normal:
            colour = _COLOURS.get(name, colour)
        source = svg(name, colour)
        for size in _SIZES:
            result.addPixmap(_pixmap(source, size), mode)
    return result
