"""Explorateur de fichiers: a folder tree with a small toolbar."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QDir, QEvent, QModelIndex, QSize, pyqtSignal
from PyQt6.QtGui import QFileSystemModel
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from edupymac import icons

_FILTERS = ["*.py", "*.pyw", "*.txt", "*.csv", "*.json", "*.db", "*.sqlite", "*.ipynb", "*.md"]


class FileExplorer(QWidget):
    """Folders plus the files students work with."""

    file_activated = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._model = QFileSystemModel(self)
        self._model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self._model.setNameFilters(_FILTERS)
        self._model.setNameFilterDisables(False)  # hide, don't grey out

        self._tree = QTreeView()
        self._tree.setModel(self._model)
        self._tree.setHeaderHidden(True)
        for column in (1, 2, 3):
            self._tree.hideColumn(column)
        self._tree.doubleClicked.connect(self._on_double_clicked)

        bar = QHBoxLayout()
        bar.setContentsMargins(6, 0, 6, 2)
        bar.setSpacing(2)
        self._buttons: dict[str, QToolButton] = {}
        # Names are icon files in resources/icons.
        for name, tip, slot in (
            ("Up", "Dossier parent", self.go_up),
            ("Folders", "Dossier personnel", self.go_home),
            ("FileOpen", "Choisir un dossier", self.choose_folder),
        ):
            button = QToolButton()
            button.setAutoRaise(True)  # flat until hovered, like a Finder toolbar
            button.setIconSize(QSize(16, 16))
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.clicked.connect(slot)
            self._buttons[name] = button
            bar.addWidget(button)
        bar.addStretch()
        self._apply_icons()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(bar)
        layout.addWidget(self._tree)

        self._root = Path.home()
        self.set_root(self._root)

    def _apply_icons(self) -> None:
        for name, button in self._buttons.items():
            button.setIcon(icons.icon(name))

    def changeEvent(self, event: QEvent | None) -> None:
        super().changeEvent(event)
        if event is not None and event.type() in icons.PALETTE_EVENTS:
            self._apply_icons()  # follow a light/dark switch

    def set_root(self, path: str | Path) -> None:
        """Show ``path`` as the top of the tree."""
        self._root = Path(path)
        self._model.setRootPath(str(self._root))
        self._tree.setRootIndex(self._model.index(str(self._root)))

    def root(self) -> Path:
        """The folder currently shown."""
        return self._root

    def go_up(self) -> None:
        """Go to the parent folder."""
        self.set_root(self._root.parent)

    def go_home(self) -> None:
        """Go to the user's home folder."""
        self.set_root(Path.home())

    def choose_folder(self) -> None:
        """Pick a folder with a dialog."""
        folder = QFileDialog.getExistingDirectory(self, "Choisir un dossier", str(self._root))
        if folder:
            self.set_root(folder)

    def _on_double_clicked(self, index: QModelIndex) -> None:
        if not self._model.isDir(index):
            self.file_activated.emit(self._model.filePath(index))
