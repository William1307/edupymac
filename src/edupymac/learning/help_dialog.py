"""The « Aide lycee » dialog: searchable list of the lycee module functions."""

from __future__ import annotations

from html import escape

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .lycee_reference import LYCEE_FUNCTIONS, LYCEE_VERSION, LyceeFunction


class LyceeHelpDialog(QDialog):
    """Search field, function list on the left, HTML details on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Aide lycee")
        self.resize(820, 520)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Rechercher une fonction…")
        self._search.setClearButtonEnabled(True)
        self._list = QListWidget()
        self._details = QTextBrowser()

        left = QVBoxLayout()
        left.addWidget(self._search)
        left.addWidget(self._list)
        layout = QHBoxLayout(self)
        layout.addLayout(left, 1)
        layout.addWidget(self._details, 2)

        self._search.textChanged.connect(self._filter)
        self._list.currentItemChanged.connect(self._show_current)
        self._filter("")
        self._details.setHtml(f"<p>Module <b>lycee</b> version {escape(LYCEE_VERSION)}.</p>")

    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        self._list.clear()
        for f in LYCEE_FUNCTIONS:
            if needle in f.name.lower() or needle in f.description.lower():
                self._list.addItem(f.name)

    def _show_current(self) -> None:
        item = self._list.currentItem()
        if item is not None:
            self._details.setHtml(_render(_by_name(item.text())))

    def select(self, name: str) -> bool:
        """Show the details of a function; returns False if it does not exist."""
        if not any(f.name == name for f in LYCEE_FUNCTIONS):
            return False
        matches = self._list.findItems(name, Qt.MatchFlag.MatchExactly)
        if not matches:
            self._search.clear()  # the filter was hiding it
            matches = self._list.findItems(name, Qt.MatchFlag.MatchExactly)
        self._list.setCurrentItem(matches[0])
        return True


def _by_name(name: str) -> LyceeFunction:
    return next(f for f in LYCEE_FUNCTIONS if f.name == name)


def _render(f: LyceeFunction) -> str:
    return (
        f"<h3><code>{escape(f.signature)}</code></h3>"
        f"<p>{escape(f.description)}</p>"
        f"<p><b>Exemple</b></p><pre>{escape(f.example)}</pre>"
    )
