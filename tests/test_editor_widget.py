from PyQt6.Qsci import QsciLexerPython
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtTest import QTest

from edupymac.editor import CodeEditor


def make(qtbot, text=""):
    ed = CodeEditor()
    qtbot.addWidget(ed)
    ed.show()  # Scintilla only reports cursor changes once shown
    ed.setText(text)
    ed.setModified(False)
    return ed


def test_python_lexer_and_margins(qtbot):
    ed = make(qtbot, "print(1)\n")
    assert isinstance(ed.lexer(), QsciLexerPython)
    assert ed.marginWidth(0) > 0  # line numbers
    assert ed.marginWidth(1) > 0  # breakpoints
    assert ed.marginWidth(2) > 0  # folding
    assert ed.edgeColumn() == 80  # EduPython's right edge


def test_breakpoints_toggle_and_signal(qtbot):
    ed = make(qtbot, "a\nb\nc\n")
    with qtbot.waitSignal(ed.breakpoints_changed):
        ed.toggle_breakpoint(2)
    assert ed.breakpoints() == {2}
    ed.toggle_breakpoint(3)
    assert ed.breakpoints() == {2, 3}
    ed.toggle_breakpoint(2)
    assert ed.breakpoints() == {3}
    with qtbot.waitSignal(ed.breakpoints_changed):
        ed.clear_breakpoints()
    assert ed.breakpoints() == set()


def test_breakpoint_margin_click_toggles(qtbot):
    ed = make(qtbot, "a\nb\n")
    _click_margin(ed, 1, line=2)
    assert ed.breakpoints() == {2}


def test_line_number_margin_click_does_not_toggle(qtbot):
    ed = make(qtbot, "a\nb\n")
    _click_margin(ed, 0, line=1)
    assert ed.breakpoints() == set()


def test_tab_indents_selected_lines(qtbot):
    ed = make(qtbot, "a\nb\nc\n")
    ed.setSelection(0, 0, 1, 1)
    ed.keyPressEvent(_key(Qt.Key.Key_Tab))
    assert ed.text().split("\n")[:3] == ["    a", "    b", "c"]


def test_shift_tab_unindents_selected_lines(qtbot):
    ed = make(qtbot, "    a\n    b\nc\n")
    ed.setSelection(0, 0, 1, 5)
    ed.keyPressEvent(_key(Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier))
    assert ed.text().split("\n")[:3] == ["a", "b", "c"]


def test_enter_after_colon_adds_indent(qtbot):
    ed = make(qtbot, "if x:")
    ed.setCursorPosition(0, 5)
    ed.SendScintilla(ed.SCI_COLOURISE, 0, -1)  # styled, as on screen: the lexer must not indent too
    ed.keyPressEvent(_key(Qt.Key.Key_Return))
    assert ed.text() == "if x:\n    "


def test_enter_keeps_indent(qtbot):
    ed = make(qtbot, "    x = 1")
    ed.setCursorPosition(0, 9)
    ed.keyPressEvent(_key(Qt.Key.Key_Return))
    assert ed.text() == "    x = 1\n    "


def test_toggle_comment_single_line_reversible(qtbot):
    ed = make(qtbot, "a\nb\n")
    ed.setCursorPosition(1, 0)
    ed.toggle_comment()
    assert ed.text() == "a\n# b\n"
    ed.toggle_comment()
    assert ed.text() == "a\nb\n"


def test_toggle_comment_selection_reversible(qtbot):
    ed = make(qtbot, "a\n    b\nc\n")
    ed.setSelection(0, 0, 1, 3)
    ed.toggle_comment()
    assert ed.text() == "# a\n    # b\nc\n"
    ed.toggle_comment()
    assert ed.text() == "a\n    b\nc\n"


def test_code_to_run_selection(qtbot):
    ed = make(qtbot, "x = 1\ny = 2\n")
    ed.setCursorPosition(1, 2)
    assert ed.code_to_run_selection() == "y = 2"
    ed.setSelection(0, 0, 1, 5)
    assert ed.code_to_run_selection() == "x = 1\ny = 2"


def test_find_forward_backward_wrap(qtbot):
    ed = make(qtbot, "foo bar\nFoo baz\n")
    ed.setCursorPosition(0, 0)
    assert ed.find("foo", case_sensitive=True)
    assert ed.getSelection() == (0, 0, 0, 3)
    assert ed.find("foo")  # case-insensitive: next is "Foo"
    assert ed.getSelection()[0] == 1
    assert ed.find("foo")  # wraps
    assert ed.getSelection()[0] == 0
    assert not ed.find("zzz")


def test_find_no_wrap_and_whole_word(qtbot):
    ed = make(qtbot, "foobar foo\n")
    ed.setCursorPosition(0, 0)
    assert ed.find("foo", whole_word=True)
    assert ed.getSelection() == (0, 7, 0, 10)
    assert not ed.find("foo", whole_word=True, wrap=False)


def test_find_backward(qtbot):
    ed = make(qtbot, "ab ab\n")
    ed.setCursorPosition(0, 5)
    assert ed.find("ab", forward=False)
    assert ed.getSelection() == (0, 3, 0, 5)


def test_replace_all(qtbot):
    ed = make(qtbot, "a A a\nb\n")
    assert ed.replace_all("a", "x") == 3
    assert ed.text() == "x x x\nb\n"
    assert ed.replace_all("x", "y", case_sensitive=True) == 3
    assert ed.replace_all("zzz", "y") == 0


def test_go_to_line_is_one_based(qtbot):
    ed = make(qtbot, "a\nb\nc\n")
    ed.go_to_line(3)
    assert ed.getCursorPosition()[0] == 2


def test_cursor_moved_one_based(qtbot):
    ed = make(qtbot, "abc\ndef\n")
    with qtbot.waitSignal(ed.cursor_moved) as blocker:
        ed.setCursorPosition(1, 2)
    assert blocker.args == [2, 3]


def test_current_line_marker(qtbot):
    ed = make(qtbot, "a\nb\n")
    ed.set_current_line(2)
    assert ed.markersAtLine(1) != 0
    ed.set_current_line(1)
    assert ed.markersAtLine(1) == 0
    assert ed.markersAtLine(0) != 0
    ed.set_current_line(None)
    assert ed.markersAtLine(0) == 0


def test_ctrl_wheel_emits_zoom_without_zooming(qtbot):
    ed = make(qtbot, "a\n")
    before = ed.SendScintilla(ed.SCI_GETZOOM)
    got = []
    ed.zoom_requested.connect(got.append)
    for dy, expected in ((120, 1), (-120, -1)):
        ed.wheelEvent(_wheel(dy, Qt.KeyboardModifier.ControlModifier))
        assert got[-1] == expected
    assert ed.SendScintilla(ed.SCI_GETZOOM) == before


def test_plain_wheel_does_not_emit_zoom(qtbot):
    ed = make(qtbot, "a\n")
    got = []
    ed.zoom_requested.connect(got.append)
    ed.wheelEvent(_wheel(120, Qt.KeyboardModifier.NoModifier))
    assert got == []


def test_font_size_and_theme(qtbot):
    ed = make(qtbot, "a\n")
    ed.set_font_size(18)
    assert ed.lexer().font(QsciLexerPython.Default).pointSize() == 18
    ed.set_theme("clair")
    assert _paper(ed).lightness() > 128
    ed.set_theme("sombre")
    assert _paper(ed).lightness() < 128


def test_default_theme_is_dark(qtbot):
    ed = make(qtbot)
    assert _paper(ed).lightness() < 128


def _paper(ed):
    return ed.lexer().paper(QsciLexerPython.Default)


def _click_margin(ed, margin, line):
    x = sum(ed.marginWidth(m) for m in range(margin)) + ed.marginWidth(margin) // 2
    y = ed.SendScintilla(ed.SCI_POINTYFROMPOSITION, 0, ed.positionFromLineIndex(line - 1, 0)) + 3
    QTest.mouseClick(ed.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(x, y))


def _key(key, modifiers=Qt.KeyboardModifier.NoModifier):
    from PyQt6.QtCore import QEvent
    from PyQt6.QtGui import QKeyEvent

    return QKeyEvent(QEvent.Type.KeyPress, key, modifiers)


def _wheel(dy, modifiers):
    return QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, dy),
        Qt.MouseButton.NoButton,
        modifiers,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
