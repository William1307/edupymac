"""« Rechercher dans les fichiers »: search a text in the Python files of a folder."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

MAX_RESULTS = 1000
MAX_FILE_SIZE = 1024 * 1024
_SKIPPED_DIRS = {"__pycache__", ".venv", "node_modules", "Library"}  # Library: macOS app data


# shortcut: runs on the UI thread, fine for a student's folder;
# move to a QThread if large folders get slow.
def search_files(
    folder: str | Path,
    text: str,
    *,
    case_sensitive: bool = False,
    pattern: str = "*.py",
) -> list[tuple[str, int, str]]:
    """Return ``(absolute path, 1-based line number, line)`` for every line containing ``text``."""
    if not text:
        return []
    needle = text if case_sensitive else text.casefold()
    results: list[tuple[str, int, str]] = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in _SKIPPED_DIRS)
        for name in sorted(files):
            if not fnmatch.fnmatch(name, pattern):
                continue
            path = os.path.abspath(os.path.join(root, name))
            results.extend(_search_file(path, needle, case_sensitive))
            if len(results) >= MAX_RESULTS:
                return results[:MAX_RESULTS]
    return results


def _search_file(path: str, needle: str, case_sensitive: bool) -> list[tuple[str, int, str]]:
    try:
        if os.path.getsize(path) > MAX_FILE_SIZE:
            return []
        with open(path, encoding="utf-8", errors="replace") as handle:
            found = []
            for number, line in enumerate(handle, start=1):
                line = line.rstrip("\r\n")
                haystack = line if case_sensitive else line.casefold()
                if needle in haystack:
                    found.append((path, number, line))
            return found
    except OSError:
        return []


class FindInFilesDialog(QDialog):
    """« Rechercher dans les fichiers »: ask for the text, folder, file mask and case option."""

    def __init__(self, folder: str = "", text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rechercher dans les fichiers")
        self.resize(480, 180)

        self._text_edit = QLineEdit(text)
        self._folder_edit = QLineEdit(folder)
        browse_button = QPushButton("Parcourir…")
        browse_button.clicked.connect(self._browse)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self._folder_edit, 1)
        folder_row.addWidget(browse_button)

        self._pattern_edit = QLineEdit("*.py")
        self._case_check = QCheckBox("Respecter la casse")

        form = QFormLayout()
        form.addRow("Texte à rechercher :", self._text_edit)
        form.addRow("Dossier :", folder_row)
        form.addRow("Masque de fichiers :", self._pattern_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setText("Rechercher")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._case_check)
        layout.addWidget(buttons)

    def text(self) -> str:
        """The text to search for."""
        return self._text_edit.text()

    def folder(self) -> str:
        """The folder to search in."""
        return self._folder_edit.text()

    def pattern(self) -> str:
        """The file mask, for example ``*.py``."""
        return self._pattern_edit.text()

    def case_sensitive(self) -> bool:
        """Whether the search respects letter case."""
        return self._case_check.isChecked()

    def _browse(self) -> None:
        start = self._folder_edit.text()
        chosen = QFileDialog.getExistingDirectory(self, "Choisir un dossier", start)
        if chosen:
            self._folder_edit.setText(chosen)
