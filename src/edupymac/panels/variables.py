"""Variables panel: the globals of the student's namespace."""

from __future__ import annotations

from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem


class VariablesPanel(QTreeWidget):
    """Tree with columns Nom / Type / Valeur and a ``globals`` root."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(3)
        self.setHeaderLabels(["Nom", "Type", "Valeur"])
        self._root = QTreeWidgetItem(self, ["globals"])
        self._root.setExpanded(True)

    def set_variables(self, items: list[dict]) -> None:
        """Replace the content with ``{"name", "type", "repr"}`` dicts."""
        self._root.takeChildren()
        for it in items:
            QTreeWidgetItem(self._root, [str(it["name"]), str(it["type"]), str(it["repr"])])
        self._root.setExpanded(True)

    def clear_variables(self) -> None:
        """Remove every variable, keeping the ``globals`` root."""
        self.set_variables([])
