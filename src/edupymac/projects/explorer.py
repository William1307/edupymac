"""Explorateur de projets: the project's tree, as in PyScripter (Fichiers, configurations)."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from edupymac.projects.model import Project

FILES = "Fichiers"
RUN_CONFIGURATIONS = "Exécuter les Configurations"
_PATH = Qt.ItemDataRole.UserRole


class ProjectExplorer(QWidget):
    """Shows a :class:`Project`. Asks the window, via signals, for what it cannot do alone."""

    file_activated = pyqtSignal(str)
    add_files_requested = pyqtSignal()  # "Ajouter des fichiers..."
    add_active_requested = pyqtSignal()  # "Ajouter un fichier actif"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tree = QTreeWidget(self)
        self.tree.setHeaderHidden(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_menu)
        self.tree.itemDoubleClicked.connect(self._on_double_clicked)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tree)
        self.project = Project()
        self.show_project(self.project)

    def show_project(self, project: Project) -> None:
        """Display ``project`` (call again after it changes)."""
        self.project = project
        self.tree.clear()
        root = QTreeWidgetItem(self.tree, [project.name])
        files = QTreeWidgetItem(root, [FILES])
        for path in project.files:
            item = QTreeWidgetItem(files, [path.name])
            item.setData(0, _PATH, str(path))
            item.setToolTip(0, str(path))
        QTreeWidgetItem(root, [RUN_CONFIGURATIONS])
        self.tree.expandAll()

    def file_items(self) -> list[QTreeWidgetItem]:
        root = self.tree.topLevelItem(0)
        files = root.child(0) if root is not None else None
        return [files.child(i) for i in range(files.childCount())] if files else []

    def _on_double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        path = item.data(0, _PATH)
        if path:
            self.file_activated.emit(path)

    def _show_menu(self, point: QPoint) -> None:
        item = self.tree.itemAt(point)
        menu = QMenu(self)
        path = item.data(0, _PATH) if item is not None else None
        if path:
            menu.addAction("&Edition", lambda: self.file_activated.emit(path))
            menu.addAction("&Supprimer", lambda: self.remove_file(path))
        else:
            menu.addAction("&Ajouter des fichiers...", self.add_files_requested.emit)
            menu.addAction("Ajouter un fichier actif", self.add_active_requested.emit)
        menu.addSeparator()
        menu.addAction("&Tout développer", self.tree.expandAll)
        menu.addAction("&Tout Réduire", self.tree.collapseAll)
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def remove_file(self, path: str | Path) -> None:
        """Contextual menu → Supprimer: take the file out of the project."""
        self.project.remove(path)
        self.show_project(self.project)
