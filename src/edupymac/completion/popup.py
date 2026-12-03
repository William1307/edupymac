"""Completion popup: a list of candidates with a docstring pane beside it."""

from __future__ import annotations

from dataclasses import replace

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QStyle,
)

from edupymac.completion.engine import Completion

_ICONS = {
    "function": QStyle.StandardPixmap.SP_FileIcon,
    "class": QStyle.StandardPixmap.SP_ComputerIcon,
    "module": QStyle.StandardPixmap.SP_DirIcon,
    "keyword": QStyle.StandardPixmap.SP_DialogApplyButton,
}
_DEFAULT_ICON = QStyle.StandardPixmap.SP_FileDialogDetailedView


# jedi's type names, as shown to students (French UI).
TYPE_LABELS = {
    "function": "fonction",
    "class": "classe",
    "module": "module",
    "keyword": "mot-clé",
    "instance": "variable",
    "statement": "",  # jedi's catch-all (e.g. random.randint): saying nothing beats "statement"
    "param": "paramètre",
    "property": "propriété",
    "path": "fichier",
}


def type_label(kind: str) -> str:
    """French label for a jedi completion type."""
    return TYPE_LABELS.get(kind, kind)


def doc_text(name: str, signature: str, docstring: str) -> str:
    """Docstring pane text: the signature, then the docstring without a repeated signature."""
    head = signature or name
    body = docstring.strip()
    if signature and body.startswith(signature):
        body = body[len(signature) :].strip()
    return f"{head}\n\n{body}" if body else head


class CompletionPopup(QFrame):
    """Floating list of completions. It never takes focus: owners forward keys to it."""

    accepted = pyqtSignal(Completion)
    details_requested = pyqtSignal(Completion)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._all: list[Completion] = []
        self._requested: set[str] = set()
        self._loaded: set[str] = set()
        self._list = QListWidget()
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.setMinimumWidth(220)
        self._doc = QPlainTextEdit()
        self._doc.setReadOnly(True)
        self._doc.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._doc.setMinimumWidth(280)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._list)
        layout.addWidget(self._doc)
        self.resize(520, 200)
        self._list.currentRowChanged.connect(self._update_doc)

    # ------------------------------------------------------------------ public API

    def show_completions(self, items: list[Completion], global_pos: QPoint) -> None:
        """Show ``items`` with the top-left corner at ``global_pos``."""
        self._all = list(items)
        self._requested = set()
        self._loaded = set()
        if not self._fill(self._all):
            self.close()
            return
        self.move(global_pos)
        self.show()

    def filter(self, prefix: str) -> None:
        """Keep the candidates starting with ``prefix``; close when none is left."""
        if not self._fill([c for c in self._all if c.name.startswith(prefix)]):
            self.close()

    def set_details(self, name: str, signature: str, docstring: str) -> None:
        """Store lazily loaded details for the candidate called ``name``."""
        self._loaded.add(name)
        for index, c in enumerate(self._all):
            if c.name == name:
                self._all[index] = replace(c, signature=signature, docstring=docstring)
        for row in range(self._list.count()):
            item = self._list.item(row)
            c = item.data(Qt.ItemDataRole.UserRole)
            if c.name == name:
                item.setData(
                    Qt.ItemDataRole.UserRole, replace(c, signature=signature, docstring=docstring)
                )
        current = self.current_completion()
        if current is not None and current.name == name:
            self._update_doc(self._list.currentRow())

    def count(self) -> int:
        """Number of candidates currently listed."""
        return self._list.count()

    def current_completion(self) -> Completion | None:
        """The selected candidate."""
        item = self._list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def docstring_text(self) -> str:
        """Text of the docstring pane."""
        return self._doc.toPlainText()

    def handle_key(self, event: QKeyEvent) -> bool:
        """Process a navigation key. Return True when the popup consumed it."""
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            step = 1 if key == Qt.Key.Key_Down else -1
            row = max(0, min(self._list.count() - 1, self._list.currentRow() + step))
            self._list.setCurrentRow(row)
            return True
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            current = self.current_completion()
            self.close()
            if current is not None:
                self.accepted.emit(current)
            return True
        if key == Qt.Key.Key_Escape:
            self.close()
            return True
        return False

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.handle_key(event):
            super().keyPressEvent(event)

    # ------------------------------------------------------------------ helpers

    def _fill(self, items: list[Completion]) -> bool:
        self._list.clear()
        style = QApplication.style()
        for c in items:
            label = type_label(c.type)
            suffix = f"  {label}" if label else ""
            item = QListWidgetItem(
                style.standardIcon(_ICONS.get(c.type, _DEFAULT_ICON)), c.name + suffix
            )
            item.setData(Qt.ItemDataRole.UserRole, c)
            self._list.addItem(item)
        if items:
            self._list.setCurrentRow(0)
        else:
            self._doc.clear()
        return bool(items)

    def _update_doc(self, _row: int) -> None:
        c = self.current_completion()
        if c is None:
            self._doc.clear()
            return
        if not c.signature and not c.docstring and c.name not in self._loaded:
            self._doc.clear()
            if c.name not in self._requested:
                self._requested.add(c.name)
                self.details_requested.emit(c)
            return
        self._doc.setPlainText(doc_text(c.name, c.signature, c.docstring))
