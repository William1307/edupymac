"""Tab, dot and as-you-type completion, and calltips, for a ``CodeEditor``."""

from __future__ import annotations

from PyQt6.Qsci import QsciLexerPython, QsciScintilla
from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from edupymac.completion.engine import Completion, CompletionEngine
from edupymac.completion.popup import CURSOR_GAP, CompletionPopup
from edupymac.editor import CodeEditor

DOT_DELAY_MS = 250  # also the pause after typing a word before the list pops up
MIN_WORD = 2  # letters typed before the list pops up by itself, as in PyScripter
_L = QsciLexerPython
_NO_POPUP_STYLES = {
    _L.Comment,
    _L.CommentBlock,
    _L.DoubleQuotedString,
    _L.SingleQuotedString,
    _L.TripleSingleQuotedString,
    _L.TripleDoubleQuotedString,
    _L.UnclosedString,
    _L.DoubleQuotedFString,
    _L.SingleQuotedFString,
    _L.TripleSingleQuotedFString,
    _L.TripleDoubleQuotedFString,
}
_NAVIGATION_KEYS = (
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_Home,
    Qt.Key.Key_End,
    Qt.Key.Key_PageUp,
    Qt.Key.Key_PageDown,
)


def _is_ident(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


class EditorCompleter(QObject):
    """Adds jedi completion to editors via an event filter (the editor is untouched)."""

    def __init__(self, engine: CompletionEngine, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._editors: list[CodeEditor] = []
        self.popup = CompletionPopup()
        self.popup.accepted.connect(self._insert)
        self._latest_id = 0
        self._pending: dict[str, object] | None = None
        self._calltip_id = 0
        self._calltip_editor: CodeEditor | None = None
        self._dot_timer = QTimer(self)
        self._dot_timer.setSingleShot(True)
        self._dot_timer.setInterval(DOT_DELAY_MS)
        self._dot_timer.timeout.connect(self._on_dot_timeout)
        self._details_ctx: tuple[CodeEditor, str, int, int] | None = None
        self._details_ids: dict[int, tuple[int, str]] = {}
        self.popup.details_requested.connect(self._on_details_requested)
        engine.details_ready.connect(self._on_details)
        engine.completions_ready.connect(self._on_completions)
        engine.signature_ready.connect(self._on_signature)

    # ------------------------------------------------------------------ public API

    def attach(self, editor: CodeEditor) -> None:
        """Start handling completion keys for ``editor``."""
        if editor not in self._editors:
            self._editors.append(editor)
            editor.installEventFilter(self)
            # Closed tabs are deleted without detach: forget them so no timer or reply
            # touches the deleted editor.
            editor.destroyed.connect(lambda: self._forget(editor))

    def _forget(self, editor: CodeEditor) -> None:
        if editor in self._editors:
            self._editors.remove(editor)

    def detach(self, editor: CodeEditor) -> None:
        """Stop handling ``editor``."""
        if editor in self._editors:
            self._editors.remove(editor)
            editor.removeEventFilter(self)
            if self._pending and self._pending["editor"] is editor:
                self._pending = None
            self.popup.close()

    def calltip_active(self, editor: CodeEditor) -> bool:
        """Whether a calltip is currently displayed in ``editor``."""
        return bool(editor.SendScintilla(QsciScintilla.SCI_CALLTIPACTIVE))

    # ------------------------------------------------------------------ event filter

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj not in self._editors:
            return False
        kind = event.type()
        if kind == QEvent.Type.FocusOut:
            QTimer.singleShot(0, lambda: self._close_if_unfocused(obj))
            return False
        if kind != QEvent.Type.KeyPress or not isinstance(event, QKeyEvent):
            return False
        editor: CodeEditor = obj  # type: ignore[assignment]
        if self.popup.isVisible() and self.popup.handle_key(event):
            return True
        if self._is_plain_tab(event):
            if not editor.hasSelectedText() and self._before_cursor_allows_completion(editor):
                self._request_completion(editor, auto_insert=True)
                return True
            return False
        # Let the editor process the key, then react to the new text.
        key, text = event.key(), event.text()
        QTimer.singleShot(0, lambda: self._after_key(editor, key, text))
        return False

    def _close_if_unfocused(self, editor: QObject) -> None:
        if editor in self._editors and not editor.hasFocus():
            active = QApplication.activeWindow()
            if active is not self.popup:
                self.popup.close()

    @staticmethod
    def _is_plain_tab(event: QKeyEvent) -> bool:
        return (
            event.key() == Qt.Key.Key_Tab
            and event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
            == Qt.KeyboardModifier.NoModifier
        )

    @staticmethod
    def _before_cursor_allows_completion(editor: CodeEditor) -> bool:
        line, col = editor.getCursorPosition()
        if col == 0:
            return False
        ch = editor.text(line)[col - 1]
        return _is_ident(ch) or ch == "."

    # ------------------------------------------------------------------ reactions

    def _after_key(self, editor: CodeEditor, key: int, text: str) -> None:
        if editor not in self._editors:
            return
        was_open = self.popup.isVisible()
        if was_open:
            self._refresh_popup(editor, key, text)
        if text == "." or (text and _is_ident(text) and not was_open):
            self._dot_timer.start()
            self._dot_editor = editor
        elif text == "(":
            self._request_signature(editor)
        elif text == ")" and self.calltip_active(editor):
            editor.SendScintilla(QsciScintilla.SCI_CALLTIPCANCEL)

    def _refresh_popup(self, editor: CodeEditor, key: int, text: str) -> None:
        anchor = self._pending_anchor
        line, col = editor.getCursorPosition()
        if anchor is None or line != anchor[0] or col < anchor[1]:
            self.popup.close()
            return
        # isprintable: Backspace's \x08 must refilter, not close.
        if key in _NAVIGATION_KEYS or (text.isprintable() and text and not _is_ident(text)):
            self.popup.close()
            return
        prefix = editor.text(line)[anchor[1] : col]
        if not all(_is_ident(c) for c in prefix):
            self.popup.close()
            return
        self.popup.filter(prefix)
        current = self.popup.current_completion()
        # Fully typed: close, so Enter makes a new line instead of "accepting" the word.
        if self.popup.count() == 1 and current is not None and current.name == prefix:
            self.popup.close()
        if self.popup.isVisible():
            self.popup.move(self._popup_position(editor, col, line))

    def _on_dot_timeout(self) -> None:
        editor = getattr(self, "_dot_editor", None)
        if editor is None or editor not in self._editors or self.popup.isVisible():
            return
        line, col = editor.getCursorPosition()
        pending = self._pending
        if col == 0 or (pending and pending["editor"] is editor and pending["pos"] == (line, col)):
            return  # e.g. Tab was pressed first: a new request would drop its reply
        if editor.text(line)[col - 1] == "." or self._word_allows_popup(editor, line, col):
            self._request_completion(editor, auto_insert=False)

    def _word_allows_popup(self, editor: CodeEditor, line: int, col: int) -> bool:
        word = editor.text(line)[self._word_start(editor, line, col) : col]
        if len(word) < MIN_WORD or word[0].isdigit():
            return False
        pos = editor.positionFromLineIndex(line, col)
        styled = editor.SendScintilla(QsciScintilla.SCI_GETENDSTYLED)
        if styled < pos:  # the lexer styles lazily, on paint
            editor.SendScintilla(QsciScintilla.SCI_COLOURISE, styled, pos)
        return editor.SendScintilla(QsciScintilla.SCI_GETSTYLEAT, pos - 1) not in _NO_POPUP_STYLES

    # ------------------------------------------------------------------ completion

    _pending_anchor: tuple[int, int] | None = None

    def _request_completion(self, editor: CodeEditor, *, auto_insert: bool) -> None:
        line, col = editor.getCursorPosition()
        # Shared engine: the other completer's replies must never match our ids.
        self._latest_id = self._engine.next_id()
        self._pending = {
            "editor": editor,
            "pos": (line, col),
            "auto_insert": auto_insert,
        }
        self._engine.request(self._latest_id, editor.text(), line + 1, col)

    def _on_completions(self, request_id: int, items: list[Completion]) -> None:
        pending = self._pending
        if request_id != self._latest_id or pending is None:
            return
        editor: CodeEditor = pending["editor"]  # type: ignore[assignment]
        if editor not in self._editors or editor.getCursorPosition() != pending["pos"]:
            return
        self._pending = None
        if not items:
            self.popup.close()
            return
        line, col = pending["pos"]  # type: ignore[misc]
        start = self._word_start(editor, line, col)
        self._pending_anchor = (line, start)
        self._pending_editor = editor
        if pending["auto_insert"] and len(items) == 1:
            self._insert(items[0])
            return
        if len(items) == 1 and items[0].name == editor.text(line)[start:col]:
            self.popup.close()  # nothing left to complete
            return
        self._details_ctx = (editor, editor.text(), line + 1, col)
        self._details_ids = {}
        self.popup.show_completions(items, self._popup_position(editor, col, line))

    def _on_details_requested(self, completion: Completion) -> None:
        ctx = self._details_ctx
        if ctx is None:
            return
        _, source, line, col = ctx
        request_id = self._engine.next_id()
        self._details_ids[request_id] = (self._latest_id, completion.name)
        self._engine.request_details(request_id, source, line, col, completion.name)

    def _on_details(self, request_id: int, signature: str, docstring: str) -> None:
        # Ignore replies that belong to an earlier completion popup.
        session, name = self._details_ids.pop(request_id, (None, ""))
        if session != self._latest_id or not self.popup.isVisible():
            return
        self.popup.set_details(name, signature, docstring)

    @staticmethod
    def _word_start(editor: CodeEditor, line: int, col: int) -> int:
        text = editor.text(line)
        start = col
        while start > 0 and _is_ident(text[start - 1]):
            start -= 1
        return start

    @staticmethod
    def _popup_position(editor: CodeEditor, col: int, line: int) -> QPoint:
        """Global top-left for the popup: just right of the caret, top aligned with its line."""
        pos = editor.positionFromLineIndex(line, col)
        x = editor.SendScintilla(QsciScintilla.SCI_POINTXFROMPOSITION, 0, pos)
        y = editor.SendScintilla(QsciScintilla.SCI_POINTYFROMPOSITION, 0, pos)
        # Scintilla coordinates are relative to the viewport, not the widget frame.
        return editor.viewport().mapToGlobal(QPoint(x + CURSOR_GAP, y))

    def _insert(self, completion: Completion) -> None:
        editor = getattr(self, "_pending_editor", None)
        if editor is None or editor not in self._editors:
            return
        line, col = editor.getCursorPosition()
        prefix = editor.text(line)[self._word_start(editor, line, col) : col]
        text = completion.name[len(prefix) :] if completion.name.startswith(prefix) else ""
        if text:
            editor.insertAt(text, line, col)
            editor.setCursorPosition(line, col + len(text))

    # ------------------------------------------------------------------ calltips

    def _request_signature(self, editor: CodeEditor) -> None:
        line, col = editor.getCursorPosition()
        self._calltip_id += 1
        self._calltip_editor = editor
        self._calltip_pos = (line, col)
        self._engine.request_signature(self._calltip_id, editor.text(), line + 1, col)

    def _on_signature(self, request_id: int, text: object) -> None:
        editor = self._calltip_editor
        if request_id != self._calltip_id or editor is None or not text:
            return
        if editor not in self._editors or editor.getCursorPosition() != self._calltip_pos:
            return
        pos = editor.SendScintilla(QsciScintilla.SCI_GETCURRENTPOS)
        editor.SendScintilla(QsciScintilla.SCI_CALLTIPSHOW, pos, str(text).encode("utf-8"))
