"""The Sorties panel: a read-only log for the output of the Outils tools."""

from __future__ import annotations

from PyQt6.QtGui import QFont, QFontDatabase, QTextCursor
from PyQt6.QtWidgets import QPlainTextEdit, QWidget


class OutputPanel(QPlainTextEdit):
    """Read-only, monospace text area that follows the end of the log."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)

    def append_text(self, text: str) -> None:
        """Append ``text`` at the end (no newline added) and scroll to the bottom."""
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())

    def clear_output(self) -> None:
        """Remove all text."""
        self.clear()

    def set_font_size(self, points: int) -> None:
        """Change the font size in points."""
        font = self.font()
        font.setPointSize(points)
        self.setFont(font)
