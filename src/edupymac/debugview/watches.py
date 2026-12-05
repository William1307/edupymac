"""Watches panel (Surveillances): expressions evaluated at every pause."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


class _WatchTree(QTreeWidget):
    delete_pressed = pyqtSignal()

    def keyPressEvent(self, event: QKeyEvent | None) -> None:
        if event is not None and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_pressed.emit()
            return
        super().keyPressEvent(event)


class WatchesPanel(QWidget):
    """A line edit to add expressions and a tree of ``Expression`` / ``Valeur``."""

    expressions_changed = pyqtSignal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Expression à surveiller")
        self._add_button = QPushButton("Ajouter")
        self._remove_button = QPushButton("Supprimer")
        self._tree = _WatchTree()
        self._tree.setColumnCount(2)
        self._tree.setHeaderLabels(["Expression", "Valeur"])
        self._tree.setRootIsDecorated(False)

        top = QHBoxLayout()
        top.addWidget(self._edit, 1)
        top.addWidget(self._add_button)
        top.addWidget(self._remove_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addWidget(self._tree, 1)

        self._edit.returnPressed.connect(self._add)
        self._add_button.clicked.connect(self._add)
        self._remove_button.clicked.connect(self._remove)
        self._tree.delete_pressed.connect(self._remove)

    def expressions(self) -> list[str]:
        """The watched expressions, in display order."""
        return [self._tree.topLevelItem(i).text(0) for i in range(self._tree.topLevelItemCount())]

    def set_values(self, values: list[dict]) -> None:
        """Show ``{"expr", "repr"}`` dicts, matched to the rows by expression."""
        by_expr = {v["expr"]: v["repr"] for v in values}
        for i in range(self._tree.topLevelItemCount()):
            item = self._tree.topLevelItem(i)
            item.setText(1, by_expr.get(item.text(0), ""))

    def clear_values(self) -> None:
        """Blank every value, keeping the expressions."""
        for i in range(self._tree.topLevelItemCount()):
            self._tree.topLevelItem(i).setText(1, "")

    def _add(self) -> None:
        self.add_expression(self._edit.text())
        self._edit.clear()

    def add_expression(self, text: str) -> None:
        """Watch ``text``, unless it is blank or already watched."""
        text = text.strip()
        if not text or text in self.expressions():
            return
        QTreeWidgetItem(self._tree, [text, ""])
        self.expressions_changed.emit(self.expressions())

    def _remove(self) -> None:
        item = self._tree.currentItem()
        if item is None or not item.isSelected():
            return
        self._tree.takeTopLevelItem(self._tree.indexOfTopLevelItem(item))
        self.expressions_changed.emit(self.expressions())
