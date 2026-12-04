"""Tab and as-you-type completion for the console's input line."""

from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from edupymac.completion.editor import DOT_DELAY_MS, MIN_WORD
from edupymac.completion.engine import Completion, CompletionEngine
from edupymac.completion.popup import CURSOR_GAP, CompletionPopup
from edupymac.console import CONTINUATION_PROMPT, PROMPT, ConsoleWidget

_NAVIGATION_KEYS = (
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_Home,
    Qt.Key.Key_End,
    Qt.Key.Key_Up,
    Qt.Key.Key_Down,
)


def _is_ident(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def _word_start(text: str, col: int) -> int:
    while col > 0 and _is_ident(text[col - 1]):
        col -= 1
    return col


def _is_import(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith(("import ", "from "))


def _in_string_or_comment(code: str) -> bool:
    """Whether the end of one line of ``code`` is inside a string or a comment."""
    quote, i = "", 0
    while i < len(code):
        if quote:
            if code[i] == "\\":
                i += 1
            elif code.startswith(quote, i):
                i += len(quote) - 1
                quote = ""
        elif code[i] == "#":
            return True
        elif code[i] in "'\"":
            quote = code[i] * 3 if code.startswith(code[i] * 3, i) else code[i]
            i += len(quote) - 1
        i += 1
    return bool(quote)


class ConsoleCompleter(QObject):
    """Completes the console input line with jedi on Tab."""

    def __init__(self, engine: CompletionEngine, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._console: ConsoleWidget | None = None
        self._namespace: list[tuple[str, str]] = []
        self.popup = CompletionPopup()
        self.popup.accepted.connect(self._insert)
        self._latest_id = 0
        self._pending: tuple[int, int, bool] | None = None  # block number, column, auto_insert
        self._anchor: tuple[int, int] | None = None  # block number, word start column
        self._details_ctx: tuple[str, int, int] | None = None
        self._pending_ctx: tuple[str, int, int] = ("", 1, 0)
        self._details_ids: dict[int, tuple[int, str]] = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DOT_DELAY_MS)
        self._timer.timeout.connect(self._on_typing_pause)
        self.popup.details_requested.connect(self._on_details_requested)
        engine.details_ready.connect(self._on_details)
        engine.completions_ready.connect(self._on_completions)

    # ------------------------------------------------------------------ public API

    def attach(self, console: ConsoleWidget) -> None:
        """Start handling Tab for ``console``."""
        if self._console is console:
            return
        if self._console is not None:
            self.detach(self._console)
        self._console = console
        console.installEventFilter(self)
        console.destroyed.connect(self._forget)

    def _forget(self) -> None:
        # The console was deleted without detach: no timer or reply may touch it.
        self._console = None
        self._pending = None

    def detach(self, console: ConsoleWidget) -> None:
        """Stop handling ``console``."""
        if self._console is console:
            console.removeEventFilter(self)
            console.destroyed.disconnect(self._forget)
            self._console = None
            self._pending = None
            self.popup.close()

    def set_namespace(self, items: list[dict]) -> None:
        """Remember the runtime variables (``name``, ``type``) to offer as completions."""
        self._namespace = [(str(i["name"]), str(i.get("type", ""))) for i in items if "name" in i]

    # ------------------------------------------------------------------ event filter

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is not self._console:
            return False
        kind = event.type()
        if kind == QEvent.Type.FocusOut:
            QTimer.singleShot(0, self._close_if_unfocused)
            return False
        if kind != QEvent.Type.KeyPress or not isinstance(event, QKeyEvent):
            return False
        if self.popup.isVisible() and self.popup.handle_key(event):
            return True
        if event.key() == Qt.Key.Key_Tab and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            if self._can_complete():
                self._request(auto_insert=True)
                return True
            return False
        key, text = event.key(), event.text()
        QTimer.singleShot(0, lambda: self._after_key(key, text))
        return False

    def _close_if_unfocused(self) -> None:
        console = self._console
        if console is not None and not console.hasFocus():
            if QApplication.activeWindow() is not self.popup:
                self.popup.close()

    # ------------------------------------------------------------------ input line

    def _input_state(self) -> tuple[str, int, int] | None:
        """Return (input text, cursor column inside it, block number), or None."""
        console = self._console
        if console is None:
            return None
        cursor = console.textCursor()
        block = console.document().lastBlock()
        if cursor.block().blockNumber() != block.blockNumber():
            return None
        text = block.text()
        for prompt in (PROMPT, CONTINUATION_PROMPT):
            if text.startswith(prompt):
                col = cursor.positionInBlock() - len(prompt)
                if col < 0:
                    return None
                return text[len(prompt) :], col, block.blockNumber()
        return None

    def _can_complete(self) -> bool:
        console = self._console
        state = self._input_state()
        if console is None or state is None or console.textCursor().hasSelection():
            return False
        text, col, _ = state
        return col > 0 and (_is_ident(text[col - 1]) or text[col - 1] == ".")

    def _request(self, *, auto_insert: bool) -> None:
        console = self._console
        state = self._input_state()
        if console is None or state is None:
            return
        text, col, block = state
        imports = [h for h in console.history() if _is_import(h)]
        source = "\n".join([*imports, text])
        # Shared engine: the other completer's replies must never match our ids.
        self._latest_id = self._engine.next_id()
        self._pending = (block, col, auto_insert)
        self._pending_ctx = (source, len(imports) + 1, col)
        self._engine.request(self._latest_id, source, len(imports) + 1, col, None, self._namespace)

    def _on_completions(self, request_id: int, items: list[Completion]) -> None:
        pending = self._pending
        state = self._input_state()
        if request_id != self._latest_id or pending is None or state is None:
            return
        text, col, block = state
        if (block, col, pending[2]) != pending:
            return
        self._pending = None
        if not items:
            self.popup.close()
            return
        start = _word_start(text, col)
        self._anchor = (block, start)
        if pending[2] and len(items) == 1:
            self._insert(items[0])
            return
        if len(items) == 1 and items[0].name == text[start:col]:
            self.popup.close()  # nothing left to complete
            return
        self._details_ctx = self._pending_ctx
        self._details_ids = {}
        self.popup.show_completions(items, self._popup_position())

    def _on_details_requested(self, completion: Completion) -> None:
        ctx = self._details_ctx
        if ctx is None:
            return
        source, line, col = ctx
        request_id = self._engine.next_id()
        self._details_ids[request_id] = (self._latest_id, completion.name)
        self._engine.request_details(request_id, source, line, col, completion.name)

    def _on_details(self, request_id: int, signature: str, docstring: str) -> None:
        # Ignore replies that belong to an earlier completion popup.
        session, name = self._details_ids.pop(request_id, (None, ""))
        if session != self._latest_id or not self.popup.isVisible():
            return
        self.popup.set_details(name, signature, docstring)

    def _popup_position(self) -> QPoint:
        console = self._console
        assert console is not None
        rect = console.cursorRect()
        # cursorRect is relative to the viewport, not the widget frame.
        return console.viewport().mapToGlobal(rect.topLeft() + QPoint(CURSOR_GAP, 0))

    def _insert(self, completion: Completion) -> None:
        console = self._console
        state = self._input_state()
        if console is None or state is None:
            return
        text, col, _ = state
        prefix = text[_word_start(text, col) : col]
        if completion.name.startswith(prefix) and completion.name != prefix:
            cursor = console.textCursor()
            cursor.insertText(completion.name[len(prefix) :])
            console.setTextCursor(cursor)

    # ------------------------------------------------------------------ typing while open

    def _after_key(self, key: int, text: str) -> None:
        console = self._console
        if console is None:
            return
        if not self.popup.isVisible():
            if text and _is_ident(text):
                self._timer.start()
            return
        state = self._input_state()
        anchor = self._anchor
        if state is None or anchor is None:
            self.popup.close()
            return
        line, col, block = state
        if block != anchor[0] or col < anchor[1] or key in _NAVIGATION_KEYS:
            self.popup.close()
            return
        if text.isprintable() and text and not _is_ident(text):  # not Backspace's \x08
            self.popup.close()
            return
        prefix = line[anchor[1] : col]
        if not all(_is_ident(c) for c in prefix):
            self.popup.close()
            return
        self.popup.filter(prefix)
        current = self.popup.current_completion()
        # Fully typed: close, so Enter runs the line instead of "accepting" the word.
        if self.popup.count() == 1 and current is not None and current.name == prefix:
            self.popup.close()
        if self.popup.isVisible():
            self.popup.move(self._popup_position())

    def _on_typing_pause(self) -> None:
        state = self._input_state()
        if self.popup.isVisible() or state is None or not self._can_complete():
            return
        text, col, block = state
        if self._pending and self._pending[:2] == (block, col):
            return  # e.g. Tab was pressed first: a new request would drop its reply
        word = text[_word_start(text, col) : col]
        if len(word) >= MIN_WORD and not word[0].isdigit():
            if not _in_string_or_comment(text[:col]):
                self._request(auto_insert=False)
