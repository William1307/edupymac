"""ConsoleWidget: a REPL view with no process logic."""

from __future__ import annotations

import re

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFontDatabase,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QTextCharFormat,
    QTextCursor,
    QWheelEvent,
)
from PyQt6.QtWidgets import QPlainTextEdit

PROMPT = ">>> "
CONTINUATION_PROMPT = "... "

_LOCATION_RE = re.compile(r'File "([^"]+)", line (\d+)')

# Normal output uses the palette's text colour, so the console follows light/dark mode.
_STDERR = QColor("#ff6b6b")
_INFO = QColor("#808080")


def _qlen(text: str) -> int:
    """Length of ``text`` in UTF-16 code units, which is how Qt counts positions."""
    return len(text.encode("utf-16-le")) // 2


def _format(color: QColor | None) -> QTextCharFormat:
    fmt = QTextCharFormat()
    if color is not None:
        fmt.setForeground(color)
    return fmt


class ConsoleWidget(QPlainTextEdit):
    """A REPL view: editable input after the prompt, output inserted above it."""

    submitted = pyqtSignal(str)
    location_activated = pyqtSignal(str, int)
    zoom_requested = pyqtSignal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._formats = {
            "stdout": _format(None),
            "stderr": _format(_STDERR),
            "info": _format(_INFO),
            "banner": _format(None),
        }
        self._history: list[str] = []
        self._history_index = 0
        self._draft = ""
        self._pending_lines: list[str] = []
        self._prompt_text = PROMPT
        self._input_start = 0
        self._prompt_shown = False
        self._enabled = True

        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(13)
        self.setFont(font)
        self.setUndoRedoEnabled(False)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.viewport().setAcceptDrops(False)
        self.setMouseTracking(True)

        self.show_prompt()

    # ------------------------------------------------------------------ public API

    def history(self) -> list[str]:
        """Return the submitted lines, oldest first."""
        return list(self._history)

    def show_prompt(self, continuation: bool = False) -> None:
        """Show a fresh prompt (``... `` if ``continuation``) and accept input."""
        doc = self.document()
        cursor = QTextCursor(doc)
        if self._prompt_shown:
            cursor.setPosition(self._prompt_start())
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not cursor.atBlockStart():
            cursor.insertText("\n", self._formats["stdout"])
        self._prompt_text = CONTINUATION_PROMPT if continuation else PROMPT
        cursor.insertText(self._prompt_text, self._formats["stdout"])
        self._input_start = cursor.position()
        self._prompt_shown = True
        self._history_index = len(self._history)
        self._draft = ""
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
        if self._pending_lines and self._accepting():
            line = self._pending_lines.pop(0)
            cursor.insertText(line, self._formats["stdout"])
            self._submit_current()

    def append_output(self, text: str, stream: str = "stdout") -> None:
        """Insert ``text`` above the prompt (or at the end when no prompt is shown)."""
        if not text:
            return
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        cursor = QTextCursor(self.document())
        if self._prompt_shown:
            if not text.endswith("\n"):
                text += "\n"
            cursor.setPosition(self._prompt_start())
        else:
            cursor.movePosition(QTextCursor.MoveOperation.End)
        start = cursor.position()
        cursor.insertText(text, self._formats.get(stream, self._formats["stdout"]))
        self._underline_locations(start, text)
        if self._prompt_shown:
            self._input_start += _qlen(text)
        else:
            self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def set_banner_color(self, color: QColor) -> None:
        """Colour of later ``"banner"`` output (the Python version greeting)."""
        self._formats["banner"] = _format(color)

    def print_info(self, text: str) -> None:
        """Print a muted informational line."""
        self.append_output(text if text.endswith("\n") else text + "\n", "info")

    def clear_console(self) -> None:
        """Erase everything; a shown prompt comes back with its typed input."""
        self._pending_lines.clear()
        shown = self._prompt_shown
        typed = self._input_text() if shown else ""
        continuation = self._prompt_text == CONTINUATION_PROMPT
        self._prompt_shown = False
        self.clear()
        if shown:
            self.show_prompt(continuation)
            if typed:
                self.textCursor().insertText(typed, self._formats["stdout"])

    def set_font_size(self, points: int) -> None:
        """Set the console font size in points."""
        font = self.font()
        font.setPointSize(points)
        self.setFont(font)

    def set_input_enabled(self, enabled: bool) -> None:
        """Allow or block typing without touching the prompt."""
        self._enabled = enabled

    # ------------------------------------------------------------------ helpers

    def _accepting(self) -> bool:
        return self._prompt_shown and self._enabled

    def _prompt_start(self) -> int:
        return self._input_start - _qlen(self._prompt_text)

    def _end_position(self) -> int:
        return self.document().characterCount() - 1

    def _input_text(self) -> str:
        cursor = QTextCursor(self.document())
        cursor.setPosition(self._input_start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace("\u2029", "\n")

    def _replace_input(self, text: str) -> None:
        cursor = QTextCursor(self.document())
        cursor.setPosition(self._input_start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(text, self._formats["stdout"])
        self.setTextCursor(cursor)

    def _underline_locations(self, start: int, text: str) -> None:
        for match in _LOCATION_RE.finditer(text):
            cursor = QTextCursor(self.document())
            cursor.setPosition(start + _qlen(text[: match.start()]))
            cursor.setPosition(start + _qlen(text[: match.end()]), QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            fmt.setFontUnderline(True)
            cursor.mergeCharFormat(fmt)

    def _submit_current(self) -> None:
        line = self._input_text()
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText("\n", self._formats["stdout"])
        self.setTextCursor(cursor)
        self._prompt_shown = False
        if line.strip() and (not self._history or self._history[-1] != line):
            self._history.append(line)
        self._history_index = len(self._history)
        self.ensureCursorVisible()
        self.submitted.emit(line)

    def _clamp_for_edit(self) -> None:
        """Make sure the next edit only touches the input area."""
        cursor = self.textCursor()
        start = self._input_start
        anchor, pos = cursor.anchor(), cursor.position()
        if max(anchor, pos) < start:
            cursor.setPosition(self._end_position())
        elif min(anchor, pos) < start:
            cursor.setPosition(max(anchor, start))
            cursor.setPosition(max(pos, start), QTextCursor.MoveMode.KeepAnchor)
        else:
            return
        self.setTextCursor(cursor)

    def _clamp_after_move(self) -> None:
        cursor = self.textCursor()
        if cursor.position() >= self._input_start:
            return
        keep = cursor.hasSelection() and cursor.anchor() >= self._input_start
        cursor.setPosition(
            self._input_start,
            QTextCursor.MoveMode.KeepAnchor if keep else QTextCursor.MoveMode.MoveAnchor,
        )
        self.setTextCursor(cursor)

    def _recall(self, step: int) -> None:
        if not self._history:
            return
        if self._history_index == len(self._history):
            self._draft = self._input_text()
        new_index = self._history_index + step
        if new_index < 0 or new_index > len(self._history):
            return
        self._history_index = new_index
        self._replace_input(
            self._draft if new_index == len(self._history) else self._history[new_index]
        )

    @staticmethod
    def _is_editing(event: QKeyEvent) -> bool:
        if event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            return True
        if event.matches(QKeySequence.StandardKey.Cut) or event.matches(
            QKeySequence.StandardKey.Paste
        ):
            return True
        text = event.text()
        return bool(text) and text.isprintable() or text == "\t"

    @staticmethod
    def _is_home(event: QKeyEvent) -> bool:
        return event.key() == Qt.Key.Key_Home or event.matches(
            QKeySequence.StandardKey.MoveToStartOfLine
        )

    # ------------------------------------------------------------------ events

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._accepting():
            if not self._is_editing(event) and event.key() not in (
                Qt.Key.Key_Return,
                Qt.Key.Key_Enter,
            ):
                super().keyPressEvent(event)
            return
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._submit_current()
            return
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._recall(-1 if key == Qt.Key.Key_Up else 1)
            return
        if self._is_home(event):
            cursor = self.textCursor()
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            cursor.setPosition(
                self._input_start,
                QTextCursor.MoveMode.KeepAnchor if shift else QTextCursor.MoveMode.MoveAnchor,
            )
            self.setTextCursor(cursor)
            return
        if self._is_editing(event):
            self._clamp_for_edit()
            if key == Qt.Key.Key_Backspace and self._handle_backspace(event):
                return
            super().keyPressEvent(event)
            return
        super().keyPressEvent(event)
        self._clamp_after_move()

    def _handle_backspace(self, event: QKeyEvent) -> bool:
        """Bounded backspace. Return True when the event was fully handled."""
        cursor = self.textCursor()
        if cursor.hasSelection():
            return False
        if cursor.position() <= self._input_start:
            return True
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:  # Cmd: delete to line start
            cursor.setPosition(self._input_start, QTextCursor.MoveMode.KeepAnchor)
        elif mods & Qt.KeyboardModifier.AltModifier:  # Option: delete word
            cursor.movePosition(
                QTextCursor.MoveOperation.PreviousWord, QTextCursor.MoveMode.KeepAnchor
            )
            if cursor.position() < self._input_start:
                cursor.setPosition(self._input_start, QTextCursor.MoveMode.KeepAnchor)
        else:
            return False
        cursor.removeSelectedText()
        self.setTextCursor(cursor)
        return True

    def insertFromMimeData(self, source) -> None:
        if not self._accepting() or not source.hasText():
            return
        text = source.text().replace("\r\n", "\n").replace("\r", "\n")
        self._clamp_for_edit()
        if "\n" not in text:
            self.textCursor().insertText(text, self._formats["stdout"])
            self.ensureCursorVisible()
            return
        lines = text.split("\n")
        if lines[-1] == "":
            lines.pop()
        self._pending_lines = lines[1:]
        self.textCursor().insertText(lines[0], self._formats["stdout"])
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.setTextCursor(cursor)
        self._submit_current()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() != Qt.MouseButton.LeftButton or self.textCursor().hasSelection():
            return
        location = self._location_at(event.position().toPoint())
        if location is not None:
            self.location_activated.emit(*location)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        over_link = self._location_at(event.position().toPoint()) is not None
        self.viewport().setCursor(
            Qt.CursorShape.PointingHandCursor if over_link else Qt.CursorShape.IBeamCursor
        )

    def _location_at(self, point) -> tuple[str, int] | None:
        cursor = self.cursorForPosition(point)
        block = cursor.block()
        if self._prompt_shown and block.position() >= self._prompt_start():
            return None
        text = block.text()
        pos = cursor.positionInBlock()
        for match in _LOCATION_RE.finditer(text):
            if _qlen(text[: match.start()]) <= pos < _qlen(text[: match.end()]):
                return match.group(1), int(match.group(2))
        return None

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.zoom_requested.emit(1 if delta > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)
