"""Call stack panel: the frames of the paused program."""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem

_PATH_ROLE = Qt.ItemDataRole.UserRole
_LINE_ROLE = Qt.ItemDataRole.UserRole + 1


class CallStackPanel(QTreeWidget):
    """Tree with columns Fonction / Fichier / Ligne, current frame on top."""

    frame_activated = pyqtSignal(str, int)  # full path, 1-based line

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(3)
        self.setHeaderLabels(["Fonction", "Fichier", "Ligne"])
        self.setRootIsDecorated(False)
        self.itemDoubleClicked.connect(lambda item, _col: self._activate(item))

    def set_frames(self, frames: list[dict]) -> None:
        """Show ``frames`` (outermost first, as sent by the runner); the last one is on top."""
        self.clear()
        for frame in reversed(frames):
            item = QTreeWidgetItem(
                self,
                [frame["function"], os.path.basename(frame["file"]), str(frame["line"])],
            )
            item.setData(0, _PATH_ROLE, frame["file"])
            item.setData(0, _LINE_ROLE, int(frame["line"]))
        if self.topLevelItemCount():
            self.setCurrentItem(self.topLevelItem(0))

    def clear_frames(self) -> None:
        """Remove every frame."""
        self.clear()

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        if event is not None and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()
            if item is not None:
                self._activate(item)
            return
        super().keyPressEvent(event)

    def _activate(self, item: QTreeWidgetItem) -> None:
        self.frame_activated.emit(item.data(0, _PATH_ROLE), item.data(0, _LINE_ROLE))
