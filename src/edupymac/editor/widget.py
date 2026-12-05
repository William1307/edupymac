"""The Python code editor, built on QScintilla."""

from __future__ import annotations

import builtins
import keyword

from PyQt6.Qsci import QsciLexerPython, QsciScintilla
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QKeyEvent, QWheelEvent

INDENT = 4
_LINES_MARGIN, _BREAKPOINT_MARGIN, _FOLD_MARGIN = 0, 1, 2
_BREAKPOINT_MARKER, _CURRENT_LINE_MARKER = 0, 1

_S = QsciLexerPython
_THEMES: dict[str, dict] = {
    # EduPython's dark style: slate gutter, near-black paper, orange comments.
    "sombre": {
        "paper": "#1f1f26",
        "text": "#d4d4d4",
        "caret_line": "#272730",
        "margin_paper": "#3a474e",
        "margin_text": "#9aa5ab",
        "selection": "#264f78",
        "edge": "#4a4a55",
        "styles": {
            _S.Comment: "#c38e30",
            _S.CommentBlock: "#c38e30",
            _S.Number: "#b5cea8",
            _S.DoubleQuotedString: "#ce9178",
            _S.SingleQuotedString: "#ce9178",
            _S.TripleSingleQuotedString: "#ce9178",
            _S.TripleDoubleQuotedString: "#ce9178",
            _S.Keyword: "#569cd6",
            _S.ClassName: "#4ec9b0",
            _S.FunctionMethodName: "#dcdcaa",
            _S.Decorator: "#dcdcaa",
            _S.Operator: "#d4d4d4",
            _S.UnclosedString: "#f44747",
            _S.Identifier: "#9cdcfe",  # variables, also inside an f-string's {}
            _S.HighlightedIdentifier: "#dcdcaa",  # builtins: print, input, len, range...
            _S.DoubleQuotedFString: "#ce9178",
            _S.SingleQuotedFString: "#ce9178",
            _S.TripleSingleQuotedFString: "#ce9178",
            _S.TripleDoubleQuotedFString: "#ce9178",
        },
        "bad_brace": "#f44747",
    },
    "clair": {
        "paper": "#ffffff",
        "text": "#1f1f1f",
        "caret_line": "#f2f6fc",
        "margin_paper": "#f0f0f0",
        "margin_text": "#8a8a8a",
        "selection": "#add6ff",
        "edge": "#d8d8d8",
        "styles": {
            _S.Comment: "#008000",
            _S.CommentBlock: "#008000",
            _S.Number: "#098658",
            _S.DoubleQuotedString: "#a31515",
            _S.SingleQuotedString: "#a31515",
            _S.TripleSingleQuotedString: "#a31515",
            _S.TripleDoubleQuotedString: "#a31515",
            _S.Keyword: "#0000ff",
            _S.ClassName: "#267f99",
            _S.FunctionMethodName: "#795e26",
            _S.Decorator: "#795e26",
            _S.Operator: "#1f1f1f",
            _S.UnclosedString: "#e51400",
            _S.Identifier: "#001080",
            _S.HighlightedIdentifier: "#795e26",
            _S.DoubleQuotedFString: "#a31515",
            _S.SingleQuotedFString: "#a31515",
            _S.TripleSingleQuotedFString: "#a31515",
            _S.TripleDoubleQuotedFString: "#a31515",
        },
        "bad_brace": "#e51400",
    },
}


_KEYWORDS = " ".join(sorted({*keyword.kwlist, "match", "case", "self", "cls"}))
_BUILTINS = " ".join(
    sorted(n for n in dir(builtins) if not n.startswith("_") and n not in keyword.kwlist)
)


class _PythonLexer(QsciLexerPython):
    """Python 3's keywords (QScintilla's list is Python 2's), and builtins as set 2."""

    def keywords(self, keyword_set: int) -> str | None:
        if keyword_set == 1:
            return _KEYWORDS
        if keyword_set == 2:
            return _BUILTINS
        return super().keywords(keyword_set)


def comment_color(theme: str) -> str:
    """The comment colour of ``theme`` ("sombre" or "clair"), e.g. of « # Créé par … »."""
    return _THEMES[theme]["styles"][_S.Comment]


class CodeEditor(QsciScintilla):
    """A Python editor with breakpoints, folding, themes and search helpers."""

    zoom_requested = pyqtSignal(int)
    breakpoints_changed = pyqtSignal()
    cursor_moved = pyqtSignal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._theme = "sombre"
        self._font_size = 14
        self._line_numbers = True
        self.setUtf8(True)
        self.setEolMode(QsciScintilla.EolMode.EolUnix)

        self._lexer = _PythonLexer(self)
        self._lexer.setIndentationWarning(QsciLexerPython.IndentationWarning.NoWarning)
        self.setLexer(self._lexer)

        # Indentation
        self.setIndentationsUseTabs(False)
        self.setTabWidth(INDENT)
        self.setIndentationWidth(INDENT)
        self.setAutoIndent(True)
        # keyPressEvent indents after ":"; the lexer would add a second level.
        self._lexer.setAutoIndentStyle(QsciScintilla.AiMaintain)
        self.setTabIndents(True)
        self.setBackspaceUnindents(True)
        self.setIndentationGuides(True)

        # Margins: line numbers, breakpoints, folding
        self.setMarginType(_LINES_MARGIN, QsciScintilla.MarginType.NumberMargin)
        self.setMarginLineNumbers(_LINES_MARGIN, True)
        self.setMarginType(_BREAKPOINT_MARGIN, QsciScintilla.MarginType.SymbolMargin)
        self.setMarginWidth(_BREAKPOINT_MARGIN, 16)
        self.setMarginMarkerMask(
            _BREAKPOINT_MARGIN, (1 << _BREAKPOINT_MARKER) | (1 << _CURRENT_LINE_MARKER)
        )
        self.setMarginSensitivity(_BREAKPOINT_MARGIN, True)
        self.setFolding(QsciScintilla.FoldStyle.BoxedTreeFoldStyle, _FOLD_MARGIN)
        self.markerDefine(QsciScintilla.MarkerSymbol.Circle, _BREAKPOINT_MARKER)
        self.markerDefine(QsciScintilla.MarkerSymbol.RightArrow, _CURRENT_LINE_MARKER)
        self.setMarkerBackgroundColor(QColor("#e03131"), _BREAKPOINT_MARKER)
        self.setMarkerForegroundColor(QColor("#e03131"), _BREAKPOINT_MARKER)
        self.setMarkerBackgroundColor(QColor("#f5c542"), _CURRENT_LINE_MARKER)
        self.setMarkerForegroundColor(QColor("#8a6d00"), _CURRENT_LINE_MARKER)

        # Other visuals
        self.setBraceMatching(QsciScintilla.BraceMatch.SloppyBraceMatch)
        self.setCaretLineVisible(True)
        self.setEdgeMode(QsciScintilla.EdgeMode.EdgeLine)
        self.setEdgeColumn(80)  # EduPython's right edge
        # A horizontal scrollbar only once a line is too long, as in EduPython.
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTH, 1)
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTHTRACKING, 1)

        self.marginClicked.connect(self._on_margin_clicked)
        self.cursorPositionChanged.connect(
            lambda line, col: self.cursor_moved.emit(line + 1, col + 1)
        )

        self.set_font_size(self._font_size)
        self.set_theme(self._theme)

    # ---- appearance -------------------------------------------------
    def set_font_size(self, points: int) -> None:
        """Set the editor font size in points."""
        self._font_size = points
        font = QFont("Menlo", points)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self._lexer.setFont(font)
        self.setMarginsFont(font)
        self.setMarginWidth(_LINES_MARGIN, "00000" if self._line_numbers else 0)

    def set_view_options(self, *, line_numbers: bool, word_wrap: bool, special_chars: bool) -> None:
        """Affichage options: line numbers, word wrap, visible spaces and line ends."""
        self._line_numbers = line_numbers
        self.setMarginWidth(_LINES_MARGIN, "00000" if line_numbers else 0)
        self.setWrapMode(
            QsciScintilla.WrapMode.WrapWord if word_wrap else QsciScintilla.WrapMode.WrapNone
        )
        self.setWhitespaceVisibility(
            QsciScintilla.WhitespaceVisibility.WsVisible
            if special_chars
            else QsciScintilla.WhitespaceVisibility.WsInvisible
        )
        self.setEolVisibility(special_chars)

    def set_theme(self, name: str) -> None:
        """Switch between the ``"sombre"`` and ``"clair"`` themes."""
        theme = _THEMES.get(name)
        if theme is None:
            raise ValueError(f"Unknown theme: {name!r}")
        self._theme = name
        paper, text = QColor(theme["paper"]), QColor(theme["text"])
        self._lexer.setDefaultPaper(paper)
        self._lexer.setDefaultColor(text)
        for style in range(20):
            self._lexer.setPaper(paper, style)
            self._lexer.setColor(QColor(theme["styles"].get(style, theme["text"])), style)
        self.setPaper(paper)
        self.setColor(text)
        self.setCaretForegroundColor(text)
        self.setCaretLineBackgroundColor(QColor(theme["caret_line"]))
        self.setSelectionBackgroundColor(QColor(theme["selection"]))
        self.setSelectionForegroundColor(text)
        margin_paper, margin_text = QColor(theme["margin_paper"]), QColor(theme["margin_text"])
        self.setMarginsBackgroundColor(margin_paper)
        self.setMarginsForegroundColor(margin_text)
        self.setFoldMarginColors(margin_paper, margin_paper)
        self.setEdgeColor(QColor(theme["edge"]))
        self.setMatchedBraceBackgroundColor(QColor(theme["selection"]))
        self.setMatchedBraceForegroundColor(text)
        self.setUnmatchedBraceBackgroundColor(paper)
        self.setUnmatchedBraceForegroundColor(QColor(theme["bad_brace"]))

    # ---- breakpoints ------------------------------------------------
    def toggle_breakpoint(self, line: int) -> None:
        """Toggle a breakpoint on a 1-based line."""
        index = line - 1
        if self.markersAtLine(index) & (1 << _BREAKPOINT_MARKER):
            self.markerDelete(index, _BREAKPOINT_MARKER)
        else:
            self.markerAdd(index, _BREAKPOINT_MARKER)
        self.breakpoints_changed.emit()

    def breakpoints(self) -> set[int]:
        """1-based lines that carry a breakpoint."""
        mask = 1 << _BREAKPOINT_MARKER
        found = set()
        line = self.markerFindNext(0, mask)
        while line != -1:
            found.add(line + 1)
            line = self.markerFindNext(line + 1, mask)
        return found

    def clear_breakpoints(self) -> None:
        """Remove every breakpoint."""
        self.markerDeleteAll(_BREAKPOINT_MARKER)
        self.breakpoints_changed.emit()

    def set_current_line(self, line: int | None) -> None:
        """Show the debugger arrow on a 1-based line, or clear it with ``None``."""
        self.markerDeleteAll(_CURRENT_LINE_MARKER)
        if line is not None:
            self.markerAdd(line - 1, _CURRENT_LINE_MARKER)
            self.ensureLineVisible(line - 1)

    def _on_margin_clicked(self, margin: int, line: int, _modifiers) -> None:
        if margin == _BREAKPOINT_MARGIN:
            self.toggle_breakpoint(line + 1)

    # ---- editing helpers --------------------------------------------
    def _selected_line_range(self) -> tuple[int, int]:
        if not self.hasSelectedText():
            line = self.getCursorPosition()[0]
            return line, line
        start, _, end, end_col = self.getSelection()
        if end_col == 0 and end > start:
            end -= 1
        return start, end

    def toggle_comment(self) -> None:
        """Comment or uncomment the selected lines (or the current line)."""
        first, last = self._selected_line_range()
        lines = range(first, last + 1)
        texts = {n: self.text(n).rstrip("\r\n") for n in lines}
        content = [n for n in lines if texts[n].strip()]
        uncomment = bool(content) and all(texts[n].lstrip().startswith("#") for n in content)
        had_selection = self.hasSelectedText()
        self.beginUndoAction()
        try:
            for n in content:
                text = texts[n]
                indent = len(text) - len(text.lstrip())
                if uncomment:
                    width = 2 if text[indent:].startswith("# ") else 1
                    self.setSelection(n, indent, n, indent + width)
                    self.removeSelectedText()
                else:
                    self.insertAt("# ", n, indent)
        finally:
            self.endUndoAction()
        if had_selection:  # editing clears the selection: keep the lines selected
            self.setSelection(first, 0, last, len(self.text(last).rstrip("\r\n")))

    def code_to_run_selection(self) -> str:
        """The selected text, or the current line when nothing is selected."""
        if self.hasSelectedText():
            return self.selectedText()
        return self.text(self.getCursorPosition()[0]).rstrip("\r\n")

    # ---- search -----------------------------------------------------
    def find(
        self,
        text: str,
        *,
        forward: bool = True,
        case_sensitive: bool = False,
        whole_word: bool = False,
        wrap: bool = True,
    ) -> bool:
        """Select the next (or previous) match. Returns ``False`` if there is none."""
        if not text:
            return False
        if not forward and self.hasSelectedText():
            line, col, _, _ = self.getSelection()
            self.setCursorPosition(line, col)
        return self.findFirst(text, False, case_sensitive, whole_word, wrap, forward)

    def replace_all(self, text: str, replacement: str, *, case_sensitive: bool = False) -> int:
        """Replace every match from the top of the document. Returns the count."""
        if not text:
            return 0
        count = 0
        self.beginUndoAction()
        try:
            found = self.findFirst(text, False, case_sensitive, False, False, True, 0, 0)
            while found:
                self.replace(replacement)
                count += 1
                found = self.findNext()
        finally:
            self.endUndoAction()
        return count

    def go_to_line(self, line: int) -> None:
        """Move the cursor to a 1-based line and make it visible."""
        index = max(0, min(line - 1, self.lines() - 1))
        self.setCursorPosition(index, 0)
        self.ensureLineVisible(index)

    # ---- events -----------------------------------------------------
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            super().keyPressEvent(event)
            return
        line, col = self.getCursorPosition()
        before = self.text(line)[:col].rstrip()
        super().keyPressEvent(event)
        if before.endswith(":") and not before.lstrip().startswith("#"):
            new_line, new_col = self.getCursorPosition()
            self.insertAt(" " * INDENT, new_line, new_col)
            self.setCursorPosition(new_line, new_col + INDENT)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.zoom_requested.emit(1 if delta > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)
