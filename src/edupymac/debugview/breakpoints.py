"""Breakpoints panel: where the breakpoints are set, one row per file and line."""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem

_PATH_ROLE = Qt.ItemDataRole.UserRole
_LINE_ROLE = Qt.ItemDataRole.UserRole + 1


def _display_name(name: str) -> str:
    """Base name of a file, or ``module1`` for a pseudo-file name like ``<module1>``."""
    base = os.path.basename(name)
    if base.startswith("<") and base.endswith(">"):
        return base[1:-1]
    return base


class BreakpointsPanel(QTreeWidget):
    """Tree with columns Fichier / Ligne, one row per breakpoint."""

    location_activated = pyqtSignal(str, int)  # full path or "<module1>", 1-based line

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(2)
        self.setHeaderLabels(["Fichier", "Ligne"])
        self.setRootIsDecorated(False)
        self.itemDoubleClicked.connect(lambda item, _col: self._activate(item))

    def set_breakpoints(self, breakpoints: dict[str, set[int]]) -> None:
        """Show every breakpoint, sorted by file then line; replaces the previous rows."""
        self.clear()
        for name, lines in sorted(breakpoints.items()):
            for line in sorted(lines):
                item = QTreeWidgetItem(self, [_display_name(name), str(line)])
                item.setData(0, _PATH_ROLE, name)
                item.setData(0, _LINE_ROLE, int(line))

    def clear_breakpoints(self) -> None:
        """Remove every breakpoint row."""
        self.clear()

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        if event is not None and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()
            if item is not None:
                self._activate(item)
            return
        super().keyPressEvent(event)

    def _activate(self, item: QTreeWidgetItem) -> None:
        self.location_activated.emit(item.data(0, _PATH_ROLE), item.data(0, _LINE_ROLE))
