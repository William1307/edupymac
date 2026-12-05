"""Messages panel: error messages and find-in-files results, clickable to open the location."""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem

_PATH_ROLE = Qt.ItemDataRole.UserRole
_LINE_ROLE = Qt.ItemDataRole.UserRole + 1


class MessagesPanel(QTreeWidget):
    """Tree with columns Message / Fichier / Ligne; activating a row opens its location."""

    location_activated = pyqtSignal(str, int)  # full path or "<module1>"-style name, 1-based line

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(3)
        self.setHeaderLabels(["Message", "Fichier", "Ligne"])
        self.setRootIsDecorated(False)
        self.itemDoubleClicked.connect(lambda item, _col: self._activate(item))

    def add_message(self, text: str, path: str | None = None, line: int | None = None) -> None:
        """Append a row; ``path`` and ``line`` are optional and make the row clickable."""
        file_name = os.path.basename(path).strip("<>") if path else ""
        item = QTreeWidgetItem(
            self,
            [text, file_name, "" if line is None else str(line)],
        )
        item.setData(0, _PATH_ROLE, path or "")
        item.setData(0, _LINE_ROLE, line or 0)
        self.scrollToItem(item)

    def clear_messages(self) -> None:
        """Remove every row."""
        self.clear()

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        if event is not None and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()
            if item is not None:
                self._activate(item)
            return
        super().keyPressEvent(event)

    def _activate(self, item: QTreeWidgetItem) -> None:
        path = item.data(0, _PATH_ROLE)
        line = item.data(0, _LINE_ROLE)
        if path and line:
            self.location_activated.emit(path, line)
