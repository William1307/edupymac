"""EduPython's icons (PyScripter's Material set), drawn in the palette's text colour.

The SVG files are in ``resources/icons`` (see LICENSE-PyScripter.txt there). Their
unfilled shapes take the text colour, so they are black in light mode and light grey in
dark mode, as in EduPython. Coloured parts (green Run, red Stop...) keep their colour.
"""

from functools import cache
from pathlib import Path

from PyQt6.QtCore import QByteArray, QEvent, Qt
from PyQt6.QtGui import QGuiApplication, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

ICON_DIR = Path(__file__).parent / "resources" / "icons"
# Events after which icons must be redrawn (the system switched light/dark).
PALETTE_EVENTS = (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange)
DISABLED_OPACITY = 0.35  # EduPython greys disabled buttons out by fading them
_SIZES = (16, 20, 24, 32, 40, 48)


@cache
def _source(name: str) -> str:
    return (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")


def svg(name: str, colour: str) -> str:
    """The SVG source of icon ``name`` with its unfilled shapes in ``colour``."""
    return _source(name).replace("<svg", f'<svg fill="{colour}"', 1)


def _pixmap(source: str, size: int, opacity: float = 1.0) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setOpacity(opacity)
    QSvgRenderer(QByteArray(source.encode())).render(painter)
    painter.end()
    return pixmap


def icon(name: str, palette: QPalette | None = None) -> QIcon:
    """Icon ``name`` (an SVG file name without extension) for the given palette.

    The default is the application palette: a widget with a stylesheet keeps its palette
    frozen, while the application's follows the system's light/dark switch.
    """
    palette = palette if palette is not None else QGuiApplication.palette()
    source = svg(name, palette.color(QPalette.ColorRole.WindowText).name())
    result = QIcon()
    for size in _SIZES:
        result.addPixmap(_pixmap(source, size), QIcon.Mode.Normal)
        result.addPixmap(_pixmap(source, size, DISABLED_OPACITY), QIcon.Mode.Disabled)
    return result
