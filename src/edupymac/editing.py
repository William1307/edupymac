"""Wires the editor tabs, panels, menus and status bar together (files, editing, search)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.Qsci import QsciPrinter, QsciScintilla
from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtPrintSupport import QPrintDialog
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog

from edupymac import APP_NAME, templates
from edupymac.editor import CodeEditor
from edupymac.theme import resolve
from edupymac.tools import FindInFilesDialog, search_files

if TYPE_CHECKING:
    from edupymac.main_window import MainWindow

OUTLINE_DELAY_MS = 400
VIEW_TOGGLES = ("line_numbers", "word_wrap", "special_chars")
OPEN_FILTER = "Python (*.py *.pyw);;Tous les fichiers (*)"

# Actions that only make sense with a document open.
DOCUMENT_ACTIONS = (
    "save",
    "save_as",
    "save_all",
    "print",
    "close",
    "close_all",
    "toggle_comment",
    "indent",
    "dedent",
    "find_next",
    "find_previous",
    "replace",
    "goto_line",
    "toggle_breakpoint",
    "clear_breakpoints",
    "add_watch",
    "check_syntax",
    "next_editor",
    "previous_editor",
)


class EditingController(QObject):
    """Everything about documents: new/open/save, editing commands, search, outline."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.w = window
        self.tabs = window.editor_tabs
        self._outline_timer = QTimer(self)
        self._outline_timer.setSingleShot(True)
        self._outline_timer.setInterval(OUTLINE_DELAY_MS)
        self._outline_timer.timeout.connect(self.refresh_outline)

        c = window.commands
        handlers = {
            "new": lambda: self.new_file(),
            "new_module": lambda: self.new_file("Python"),
            "open": lambda: self.open_dialog(),
            "save": lambda: self.tabs.save(),
            "save_as": lambda: self.tabs.save_as(),
            "save_all": lambda: self.tabs.save_all(),
            "print": self.print_dialog,
            "close": lambda: self.tabs.close_editor(),
            "close_all": lambda: self.tabs.close_all(),
            "undo": lambda: self._on_focus("undo"),
            "redo": lambda: self._on_focus("redo"),
            "cut": lambda: self._on_focus("cut"),
            "copy": lambda: self._on_focus("copy"),
            "paste": lambda: self._on_focus("paste"),
            "select_all": lambda: self._on_focus("selectAll"),
            "toggle_comment": lambda: self._with_editor(CodeEditor.toggle_comment),
            "indent": lambda: self._scintilla(QsciScintilla.SCI_TAB),
            "dedent": lambda: self._scintilla(QsciScintilla.SCI_BACKTAB),
            "find": self.focus_search,
            "find_next": lambda: self.find(forward=True),
            "find_previous": lambda: self.find(forward=False),
            "replace": self.replace_dialog,
            "find_in_files": self.find_in_files_dialog,
            "check_syntax": self.check_syntax,
            "add_watch": self.add_watch,
            "next_editor": lambda: self._step_tab(1),
            "previous_editor": lambda: self._step_tab(-1),
            "find_results": self.show_find_results,
            "goto_line": self.goto_line_dialog,
            "toggle_breakpoint": self.toggle_breakpoint,
            "clear_breakpoints": lambda: self._with_editor(CodeEditor.clear_breakpoints),
        }
        # Affichage toggles, applied to every editor (EduPython starts with line numbers on).
        c["line_numbers"].setChecked(True)
        for action_id in VIEW_TOGGLES:
            handlers[action_id] = lambda _checked: self._apply_view_options()
        for action_id, slot in handlers.items():
            c[action_id].triggered.connect(slot)
            c[action_id].setEnabled(True)
            c[action_id].setProperty("implemented", True)

        window.search_box.setEnabled(True)
        window.search_box.returnPressed.connect(lambda: self.find(forward=True))

        self.tabs.current_editor_changed.connect(self._on_current_changed)
        self.tabs.cursor_moved.connect(self._show_position)
        self.tabs.modified_changed.connect(self._show_modified)
        self.tabs.file_opened.connect(window.settings.add_recent_file)
        self.tabs.file_saved.connect(window.settings.add_recent_file)
        self.tabs.file_saved.connect(lambda _p: self._update_title())
        self.tabs.zoom_requested.connect(self._zoom)
        window.console.zoom_requested.connect(self._zoom)

        window.file_explorer.file_activated.connect(self.open_path)
        window.outline.line_activated.connect(self._go_to_line)

        self._on_current_changed(None)

    # ---- documents --------------------------------------------------
    def new_file(self, template: str | None = None) -> CodeEditor | None:
        """Fichier → Nouveau fichier…: ask Lycée / Python / Tortue, like EduPython."""
        if template is None:
            template, ok = QInputDialog.getItem(
                self.w,
                "Nouveau fichier",
                "Type de programme :",
                list(templates.TEMPLATE_NAMES),
                0,
                False,
            )
            if not ok:
                return None
        author = self.w.settings.author() or None
        editor = self.tabs.new_document(templates.render(template, user=author))
        self._prepare(editor)
        editor.go_to_line(templates.cursor_line(template))
        editor.setFocus()
        return editor

    def open_text(self, text: str, title: str | None = None) -> CodeEditor:
        """Open ``text`` as a new untitled document (used for the examples)."""
        editor = self.tabs.new_document(text, title)
        editor.setModified(False)
        self._prepare(editor)
        editor.go_to_line(1)
        editor.setFocus()
        return editor

    def open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.w, "Ouvrir", str(self.w.file_explorer.root()), OPEN_FILTER
        )
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> CodeEditor | None:
        """Open ``path`` in a tab (or focus it if already open)."""
        try:
            editor = self.tabs.open_file(path)
        except OSError as error:
            self.w.statusBar().showMessage(f"Impossible d'ouvrir « {path} » : {error}", 8000)
            return None
        self._prepare(editor)
        editor.setFocus()
        return editor

    def _prepare(self, editor: CodeEditor) -> None:
        """Apply the user's font size and hook the outline refresh, once per editor."""
        editor.set_font_size(self.w.settings.font_size())
        editor.set_theme(resolve(self.w.settings.theme()))
        self._apply_view_options(editor)
        if not editor.property("edupymac_wired"):
            editor.setProperty("edupymac_wired", True)
            self.w.editor_completer.attach(editor)
            editor.textChanged.connect(lambda e=editor: self._on_text_changed(e))
            editor.breakpoints_changed.connect(self._update_title)
        self._update_central_and_title()

    # ---- printing ---------------------------------------------------
    def print_dialog(self) -> None:
        """Fichier → Imprimer: the system print dialog, then the current document."""
        editor = self.tabs.current_editor()
        if editor is None:
            return
        printer = QsciPrinter()
        printer.setDocName(self.tabs.title_of(editor))
        if QPrintDialog(printer, self.w).exec() == QDialog.DialogCode.Accepted:
            self.print_to(printer, editor)

    @staticmethod
    def print_to(printer: QsciPrinter, editor: CodeEditor) -> None:
        """Print ``editor`` in black on white, whatever the theme (the dark one wastes ink)."""
        editor.SendScintilla(
            QsciScintilla.SCI_SETPRINTCOLOURMODE, QsciScintilla.SC_PRINT_BLACKONWHITE
        )
        printer.printRange(editor)

    # ---- editing ----------------------------------------------------
    def _on_focus(self, method: str) -> None:
        """Send undo/redo/copy… to whichever text widget has the focus (editor or console)."""
        widget = QApplication.focusWidget()
        fn = getattr(widget, method, None)
        if callable(fn):
            fn()

    def _with_editor(self, fn) -> None:
        editor = self.tabs.current_editor()
        if editor is not None:
            fn(editor)

    def _scintilla(self, message: int) -> None:
        editor = self.tabs.current_editor()
        if editor is not None:
            editor.SendScintilla(message)

    def toggle_breakpoint(self) -> None:
        editor = self.tabs.current_editor()
        if editor is not None:
            line, _ = editor.getCursorPosition()
            editor.toggle_breakpoint(line + 1)

    def _go_to_line(self, line: int) -> None:
        editor = self.tabs.current_editor()
        if editor is not None:
            editor.go_to_line(line)
            editor.setFocus()

    def goto_line_dialog(self) -> None:
        editor = self.tabs.current_editor()
        if editor is None:
            return
        current = editor.getCursorPosition()[0] + 1
        line, ok = QInputDialog.getInt(
            self.w, "Aller à la ligne", "Numéro de ligne :", current, 1, max(1, editor.lines())
        )
        if ok:
            self._go_to_line(line)

    # ---- search -----------------------------------------------------
    def focus_search(self) -> None:
        """Recherche → Rechercher…: open the find bar, prefilled with the selection."""
        self.w.find_toolbar.show()
        editor = self.tabs.current_editor()
        if editor is not None and editor.hasSelectedText():
            selected = editor.selectedText()
            if "\n" not in selected:
                self.w.search_box.setText(selected)
        self.w.search_box.setFocus()
        self.w.search_box.selectAll()

    def find(self, forward: bool = True) -> bool:
        text = self.w.search_box.text()
        editor = self.tabs.current_editor()
        if not text or editor is None:
            self.focus_search()
            return False
        found = editor.find(text, forward=forward)
        if not found:
            self.w.statusBar().showMessage(f"« {text} » introuvable", 4000)
        return found

    def replace_dialog(self) -> None:
        editor = self.tabs.current_editor()
        if editor is None:
            return
        text, ok = QInputDialog.getText(
            self.w, "Remplacer", "Rechercher :", text=self.w.search_box.text()
        )
        if not ok or not text:
            return
        replacement, ok = QInputDialog.getText(self.w, "Remplacer", f"Remplacer « {text} » par :")
        if not ok:
            return
        count = editor.replace_all(text, replacement)
        self.w.statusBar().showMessage(f"{count} remplacement(s)", 4000)

    # ---- outline, status bar, title ------------------------------------
    def find_in_files_dialog(self) -> None:
        """Rechercher dans les fichiers: list every matching line in the Messages panel."""
        path = self.current_path()
        folder = path.parent if path is not None else self.w.file_explorer.root()
        editor = self.tabs.current_editor()
        text = editor.selectedText() if editor is not None else ""
        dialog = FindInFilesDialog(str(folder), text, self.w)
        if dialog.exec() != QDialog.DialogCode.Accepted or not dialog.text():
            return
        results = search_files(
            dialog.folder(),
            dialog.text(),
            case_sensitive=dialog.case_sensitive(),
            pattern=dialog.pattern(),
        )
        messages = self.w.messages
        messages.clear_messages()
        for file, line, line_text in results:
            messages.add_message(line_text.strip(), file, line)
        if not results:
            messages.add_message(f"Aucun résultat pour « {dialog.text()} ».")
        self.show_find_results()

    def check_syntax(self) -> bool:
        """Vérifier la syntaxe: compile the document; list a syntax error in Messages."""
        editor = self.tabs.current_editor()
        if editor is None:
            return False
        name = self.w.running.run_name(editor)
        self.w.messages.clear_messages()
        try:
            compile(editor.text(), name, "exec")
        except (SyntaxError, ValueError) as exc:  # ValueError: a null byte in the source
            line = getattr(exc, "lineno", None) or 1
            message = getattr(exc, "msg", None) or str(exc)
            self.w.messages.add_message(f"{type(exc).__name__}: {message}", name, line)
            editor.go_to_line(line)
            self.show_find_results()
            return False
        self.w.statusBar().showMessage("Syntaxe correcte", 4000)
        return True

    def add_watch(self) -> None:
        """Watch the selection, or the word under the cursor, in the Surveillances panel."""
        editor = self.tabs.current_editor()
        if editor is None:
            return
        text = editor.selectedText() or editor.wordAtLineIndex(*editor.getCursorPosition())
        self.w.watches.add_expression(text)
        self.w.docks["watches"].show()
        self.w.docks["watches"].raise_()

    def _step_tab(self, step: int) -> None:
        if self.tabs.count():
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + step) % self.tabs.count())

    def show_find_results(self) -> None:
        """Résultats de la recherche: bring the Messages panel to the front."""
        dock = self.w.docks["messages"]
        dock.show()
        dock.raise_()

    def _on_text_changed(self, editor: CodeEditor) -> None:
        if editor is self.tabs.current_editor():
            self._outline_timer.start()

    def refresh_outline(self) -> None:
        editor = self.tabs.current_editor()
        if editor is None:
            self.w.outline.clear_outline()
        else:
            self.w.outline.set_source(editor.text())

    def _on_current_changed(self, editor: CodeEditor | None) -> None:
        has_doc = editor is not None
        for action_id in DOCUMENT_ACTIONS:
            self.w.commands[action_id].setEnabled(has_doc)
        self.refresh_outline()
        if editor is not None:
            line, col = editor.getCursorPosition()
            self._show_position(line + 1, col + 1)
            self._show_modified(editor.isModified())
        else:
            self._show_position(1, 1)
            self._show_modified(False)
        self._update_central_and_title()

    def _show_position(self, line: int, column: int) -> None:
        self.w.status_position.setText(f"{line}:{column}")

    def _show_modified(self, modified: bool) -> None:
        self.w.status_modified.setText("Modifié" if modified else "")
        self._update_title()

    def _update_central_and_title(self) -> None:
        self.w._update_central()
        self._update_title()

    def _update_title(self, *_args) -> None:
        editor = self.tabs.current_editor()
        if editor is None:
            self.w.setWindowTitle(APP_NAME)
            return
        path = self.tabs.path_of(editor)
        name = path.name if path else self.tabs.title_of(editor)
        self.w.setWindowTitle(f"{name} — {APP_NAME}")
        self.w.setWindowFilePath(str(path) if path else "")
        self.w.setWindowModified(editor.isModified())

    def _apply_view_options(self, editor: CodeEditor | None = None) -> None:
        """Affichage → Numéros de ligne / Césure / Caractères spéciaux, on one or all editors."""
        c = self.w.commands
        for target in [editor] if editor is not None else self.tabs.editors():
            target.set_view_options(
                line_numbers=c["line_numbers"].isChecked(),
                word_wrap=c["word_wrap"].isChecked(),
                special_chars=c["special_chars"].isChecked(),
            )

    def _apply_theme(self, choice: str) -> None:
        for editor in self.tabs.editors():
            editor.set_theme(resolve(choice))

    def _zoom(self, step: int) -> None:
        self.w.settings.set_font_size(self.w.settings.font_size() + step)

    def shutdown(self) -> None:
        """Called when the window closes."""
        self._outline_timer.stop()

    def current_path(self) -> Path | None:
        editor = self.tabs.current_editor()
        return self.tabs.path_of(editor) if editor is not None else None
