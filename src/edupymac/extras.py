"""Wires the Outils menu, Sorties, the Exemples menu, lycee help and the Options dialog."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QDialog

from edupymac.backend import student_python
from edupymac.learning import EXAMPLE_CATEGORIES, Example, LyceeHelpDialog, list_examples
from edupymac.preferences import Preferences, PreferencesDialog
from edupymac.tools import (
    InstallModuleDialog,
    JupyterDialog,
    JupyterServer,
    SqliteInstallDialog,
    launch_sqlite_browser,
)

if TYPE_CHECKING:
    from edupymac.main_window import MainWindow


class ExtrasController(QObject):
    """External tools, learning aids and preferences."""

    def __init__(self, window: MainWindow, python: str | None = None) -> None:
        super().__init__(window)
        self.w = window
        self.python = python or student_python()  # the interpreter student code runs with
        self.output = window.output_panel
        self.jupyter = JupyterServer(self.python, self)
        self.jupyter.output.connect(self._to_output)
        self._dialogs: dict[str, QDialog] = {}

        for action_id, slot in {
            "sqlite_browser": self.open_sqlite_browser,
            "jupyter": self.open_jupyter,
            "install_module": self.open_install_module,
            "preferences": lambda: self.open_preferences(),
            "styles": lambda: self.open_preferences(theme=True),
            "help_lycee": self.open_lycee_help,
        }.items():
            action = window.commands[action_id]
            action.triggered.connect(slot)
            action.setEnabled(True)
            action.setProperty("implemented", True)
        self.build_examples_menu()

    # ---- Outils -----------------------------------------------------
    def open_sqlite_browser(self) -> None:
        """Launch DB Browser for SQLite, installing it first if it is missing."""
        if launch_sqlite_browser():
            return
        dialog = self._dialogs.get("sqlite_install")
        if dialog is None:
            dialog = SqliteInstallDialog(self.w)
            self._dialogs["sqlite_install"] = dialog
        dialog.start()

    def open_jupyter(self) -> None:
        dialog = self._dialogs.get("jupyter")
        if dialog is None:
            dialog = JupyterDialog(self.jupyter, self.python, self.w.file_explorer.root(), self.w)
            dialog.output.connect(self._to_output)
            self._dialogs["jupyter"] = dialog
        dialog.show()
        dialog.raise_()

    def open_install_module(self) -> None:
        dialog = self._dialogs.get("install_module")
        if dialog is None:
            dialog = InstallModuleDialog(self.python, self.w)
            dialog.output.connect(self._to_output)
            self._dialogs["install_module"] = dialog
        dialog.show()
        dialog.raise_()

    def _to_output(self, text: str) -> None:
        self.output.append_text(text)

    # ---- Options / Styles ---------------------------------------------
    def open_preferences(self, theme: bool = False) -> bool:
        """Outils → Options… (Styles… opens it on the theme). True if the user clicked OK."""
        s = self.w.settings
        dialog = PreferencesDialog(
            Preferences(font_size=s.font_size(), theme=s.theme(), author=s.author()), self.w
        )
        if theme:
            dialog.focus_theme()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        self.apply_preferences(dialog.preferences())
        return True

    def apply_preferences(self, prefs: Preferences) -> None:
        s = self.w.settings
        s.set_font_size(prefs.font_size)
        s.set_theme(prefs.theme)
        s.set_author(prefs.author)

    # ---- Aide ---------------------------------------------------------
    def open_lycee_help(self, name: str | None = None) -> LyceeHelpDialog:
        dialog = self._dialogs.get("help_lycee")
        if dialog is None:
            dialog = LyceeHelpDialog(self.w)
            self._dialogs["help_lycee"] = dialog
        if name:
            dialog.select(name)
        dialog.show()
        dialog.raise_()
        return dialog

    def build_examples_menu(self) -> None:
        """Aide → Exemples: one submenu per category; an example opens as a new document."""
        menu = self.w.menus["examples"]
        menu.clear()
        examples = list_examples()
        for category in EXAMPLE_CATEGORIES:
            items = [e for e in examples if e.category == category]
            if not items:
                continue
            sub = menu.addMenu(category)
            for example in items:
                sub.addAction(example.title, lambda e=example: self.open_example(e))

    def open_example(self, example: Example):
        """Open a copy of the example as an untitled document (the original stays intact)."""
        return self.w.editing.open_text(example.read_text(), example.path.stem)

    def shutdown(self) -> None:
        self.jupyter.stop()
        if "sqlite_install" in self._dialogs:
            self._dialogs["sqlite_install"].stop()
        for dialog in self._dialogs.values():
            dialog.close()
