"""Tabbed set of code editors with open / save / close logic."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QTabWidget

from edupymac.editor.widget import CodeEditor


class EditorTabs(QTabWidget):
    """A QTabWidget holding one :class:`CodeEditor` per document."""

    current_editor_changed = pyqtSignal(object)
    file_opened = pyqtSignal(str)
    file_saved = pyqtSignal(str)
    cursor_moved = pyqtSignal(int, int)
    modified_changed = pyqtSignal(bool)
    zoom_requested = pyqtSignal(int)

    def __init__(self, parent=None, confirm_discard: Callable[[str], str] | None = None) -> None:
        super().__init__(parent)
        self._confirm_discard = confirm_discard or self._ask_discard
        self._paths: dict[CodeEditor, Path | None] = {}
        self._titles: dict[CodeEditor, str] = {}
        self._untitled_count = 0
        self.setTabsClosable(True)
        self.setMovable(True)
        self.setDocumentMode(True)
        self.tabCloseRequested.connect(self._on_tab_close_requested)
        self.currentChanged.connect(self._on_current_changed)

    # ---- queries ----------------------------------------------------
    def current_editor(self) -> CodeEditor | None:
        """The editor of the current tab, or ``None`` when no tab is open."""
        widget = self.currentWidget()
        return widget if isinstance(widget, CodeEditor) else None

    def editors(self) -> list[CodeEditor]:
        """All open editors, in tab order."""
        return [self.widget(i) for i in range(self.count())]

    def path_of(self, editor: CodeEditor) -> Path | None:
        """The file behind an editor, or ``None`` for an untitled document."""
        return self._paths.get(editor)

    def title_of(self, editor: CodeEditor) -> str:
        """The document title, without the modified marker."""
        return self._titles[editor]

    # ---- creating and opening ---------------------------------------
    def new_document(self, text: str = "", title: str | None = None) -> CodeEditor:
        """Add an empty (or prefilled) document and make it current."""
        if title is None:
            self._untitled_count += 1
            title = f"module{self._untitled_count}"
        return self._add_editor(text, title, None)

    def open_file(self, path: str | Path) -> CodeEditor:
        """Open a file in a new tab, or focus its tab if it is already open."""
        path = Path(path)
        for editor, known in self._paths.items():
            if known is not None and known.resolve() == path.resolve():
                self.setCurrentWidget(editor)
                return editor
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        editor = self._add_editor(text.replace("\r\n", "\n"), path.name, path)
        self.file_opened.emit(str(path))
        return editor

    def _add_editor(self, text: str, title: str, path: Path | None) -> CodeEditor:
        editor = CodeEditor()
        editor.setText(text)
        editor.setModified(False)
        self._paths[editor] = path
        self._titles[editor] = title
        editor.modificationChanged.connect(lambda _m, e=editor: self._refresh_tab(e))
        editor.modificationChanged.connect(lambda m, e=editor: self._forward_modified(e, m))
        editor.cursor_moved.connect(lambda line, col, e=editor: self._forward_cursor(e, line, col))
        editor.zoom_requested.connect(self.zoom_requested)
        index = self.addTab(editor, title)
        self._refresh_tab(editor)
        self.setCurrentIndex(index)
        return editor

    # ---- saving -----------------------------------------------------
    def save(self, editor: CodeEditor | None = None) -> bool:
        """Save a document; an untitled one goes through :meth:`save_as`."""
        editor = editor or self.current_editor()
        if editor is None:
            return False
        path = self._paths.get(editor)
        if path is None:
            return self.save_as(editor)
        return self._write(editor, path)

    def save_as(self, editor: CodeEditor | None = None, path: str | Path | None = None) -> bool:
        """Save under a new name. Without ``path`` a file dialog asks for one."""
        editor = editor or self.current_editor()
        if editor is None:
            return False
        if path is None:
            current = self._paths.get(editor)
            start = str(current) if current else f"{self._titles[editor]}.py"
            chosen, _filter = QFileDialog.getSaveFileName(
                self, "Enregistrer sous", start, "Python (*.py)"
            )
            if not chosen:
                return False
            path = Path(chosen)
            if not path.suffix:
                path = path.with_suffix(".py")
        return self._write(editor, Path(path))

    def save_all(self) -> bool:
        """Save every modified document. Stops and returns ``False`` on failure."""
        return all(self.save(e) for e in self.editors() if e.isModified())

    def _write(self, editor: CodeEditor, path: Path) -> bool:
        try:
            path.write_text(editor.text(), encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(
                self, "Erreur", f"Impossible d'enregistrer « {path.name} » :\n{error}"
            )
            return False
        self._paths[editor] = path
        self._titles[editor] = path.name
        editor.setModified(False)
        self._refresh_tab(editor)
        self.file_saved.emit(str(path))
        return True

    # ---- closing ----------------------------------------------------
    def close_editor(self, editor: CodeEditor | None = None) -> bool:
        """Close a tab, asking first if it has unsaved changes."""
        editor = editor or self.current_editor()
        if editor is None:
            return False
        if editor.isModified():
            answer = self._confirm_discard(self._titles[editor])
            if answer == "cancel":
                return False
            if answer == "save" and not self.save(editor):
                return False
        self.removeTab(self.indexOf(editor))
        del self._paths[editor]
        del self._titles[editor]
        editor.deleteLater()
        return True

    def close_all(self) -> bool:
        """Close every tab. Returns ``False`` as soon as the user cancels."""
        return all(self.close_editor(e) for e in self.editors())

    def _ask_discard(self, title: str) -> str:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(f"Enregistrer les modifications de « {title} » ?")
        save = box.addButton("Enregistrer", QMessageBox.ButtonRole.AcceptRole)
        discard = box.addButton("Ne pas enregistrer", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return "save"
        if clicked is discard:
            return "discard"
        return "cancel"

    # ---- internals --------------------------------------------------
    def _refresh_tab(self, editor: CodeEditor) -> None:
        index = self.indexOf(editor)
        if index < 0:
            return
        suffix = " *" if editor.isModified() else ""
        self.setTabText(index, f"{self._titles[editor]}{suffix}")
        path = self._paths.get(editor)
        self.setTabToolTip(index, str(path) if path else self._titles[editor])

    def _forward_modified(self, editor: CodeEditor, modified: bool) -> None:
        if editor is self.current_editor():
            self.modified_changed.emit(modified)

    def _forward_cursor(self, editor: CodeEditor, line: int, column: int) -> None:
        if editor is self.current_editor():
            self.cursor_moved.emit(line, column)

    def _on_current_changed(self, _index: int) -> None:
        self.current_editor_changed.emit(self.current_editor())

    def _on_tab_close_requested(self, index: int) -> None:
        self.close_editor(self.widget(index))
