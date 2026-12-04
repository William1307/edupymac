"""Wires the Projet menu, the Explorateur de projets and the recent projects together."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from edupymac.projects import EXTENSION, FILTER, Project

if TYPE_CHECKING:
    from edupymac.main_window import MainWindow

FILE_FILTER = "Python (*.py *.pyw);;Tous les fichiers (*)"


class ProjectController(QObject):
    """Projet → Nouveau / Ouvrir / Sauvegarder, and the explorer's own commands."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.w = window
        self.explorer = window.project_explorer
        # The window's hook (tests answer without a dialog), else ask the user.
        self._ask = window._confirm_discard or self._ask_save
        c = window.commands
        handlers = {
            "new_project": self.new_project,
            "open_project": lambda: self.open_dialog(),
            "save_project": self.save,
            "save_project_as": self.save_as,
            "project_explorer": self.show_explorer,
        }
        for action_id, slot in handlers.items():
            c[action_id].triggered.connect(slot)
            c[action_id].setEnabled(True)
            c[action_id].setProperty("implemented", True)

        self.explorer.file_activated.connect(window.open_path)
        self.explorer.add_files_requested.connect(self.add_files_dialog)
        self.explorer.add_active_requested.connect(self.add_active_file)
        window.settings.recent_projects_changed.connect(self._rebuild_recent_menu)
        self._rebuild_recent_menu()

    @property
    def project(self) -> Project:
        return self.explorer.project

    # ---- commands ---------------------------------------------------
    def new_project(self) -> bool:
        """Projet → Nouveau projet (after offering to save the current one)."""
        if not self.confirm_close():
            return False
        self.explorer.show_project(Project())
        self.show_explorer()
        return True

    def open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.w, "Ouvrir un projet", str(Path.home()), FILTER)
        if path:
            self.open_project(path)

    def open_project(self, path: str) -> bool:
        """Open the project at ``path``; explain in the status bar if it cannot be read."""
        if not self.confirm_close():
            return False
        try:
            project = Project.load(path)
        except (OSError, ValueError) as error:
            self.w.statusBar().showMessage(f"Impossible d'ouvrir le projet : {error}", 8000)
            return False
        self.explorer.show_project(project)
        self.w.settings.add_recent_project(str(project.path))
        self.show_explorer()
        return True

    def save(self) -> bool:
        """Projet → Sauvegarder le projet (asks for a name the first time)."""
        if self.project.path is None:
            return self.save_as()
        return self._write(None)

    def save_as(self) -> bool:
        start = str(self.project.path or Path.home() / f"projet{EXTENSION}")
        path, _ = QFileDialog.getSaveFileName(self.w, "Sauvegarder le projet sous", start, FILTER)
        if not path:
            return False
        if not path.endswith(EXTENSION):
            path += EXTENSION
        return self._write(path)

    def _write(self, path: str | None) -> bool:
        try:
            self.project.save(path)
        except OSError as error:
            self.w.statusBar().showMessage(f"Impossible d'enregistrer le projet : {error}", 8000)
            return False
        self.explorer.show_project(self.project)  # the root shows the new name
        self.w.settings.add_recent_project(str(self.project.path))
        return True

    def add_files_dialog(self) -> None:
        """Explorer → Ajouter des fichiers..."""
        paths, _ = QFileDialog.getOpenFileNames(
            self.w, "Ajouter des fichiers", str(self.w.file_explorer.root()), FILE_FILTER
        )
        self.add_files(paths)

    def add_active_file(self) -> None:
        """Explorer → Ajouter un fichier actif (the current document, once saved)."""
        path = self.w.editing.current_path()
        if path is None:
            self.w.statusBar().showMessage("Enregistrez d'abord le fichier actif.", 5000)
            return
        self.add_files([str(path)])

    def add_files(self, paths: list[str]) -> None:
        if any([self.project.add(p) for p in paths]):
            self.explorer.show_project(self.project)

    def show_explorer(self) -> None:
        """Projet → Explorateur de projets: bring the panel out."""
        dock = self.w.docks["projects"]
        if dock.isHidden():
            self.w.slide_out("projects")
        dock.raise_()

    def confirm_close(self) -> bool:
        """Offer to save a modified project. ``False`` if the user cancels."""
        if not self.project.modified:
            return True
        answer = self._ask(f"projet {self.project.name}")
        if answer == "save":
            return self.save()
        return answer == "discard"

    def _ask_save(self, title: str) -> str:
        """``"save"``, ``"discard"`` or ``"cancel"``, like the documents' question."""
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self.w,
            "Projet modifié",
            f"Enregistrer les modifications du {title} ?",
            buttons.Save | buttons.Discard | buttons.Cancel,
            buttons.Save,
        )
        return {buttons.Save: "save", buttons.Discard: "discard"}.get(answer, "cancel")

    def _rebuild_recent_menu(self) -> None:
        menu = self.w.menus["recent_projects"]
        menu.clear()
        projects = self.w.settings.recent_projects()
        if not projects:
            menu.addAction("(aucun projet récent)").setEnabled(False)
            return
        for path in projects:
            menu.addAction(path, lambda p=path: self.open_project(p))
