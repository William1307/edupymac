from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt
from PyQt6.QtGui import QTextCursor, QWheelEvent
from PyQt6.QtTest import QSignalSpy
from PyQt6.QtWidgets import QApplication

from edupymac.console import ConsoleWidget

PROMPT = ">>> "


def make(qtbot):
    w = ConsoleWidget()
    qtbot.addWidget(w)
    w.show()
    return w


def type_text(qtbot, w, text):
    qtbot.keyClicks(w, text)


def submit(qtbot, w, text):
    type_text(qtbot, w, text)
    qtbot.keyClick(w, Qt.Key.Key_Return)


def test_starts_with_prompt(qtbot):
    w = make(qtbot)
    assert w.toPlainText() == PROMPT


def test_enter_emits_submitted_and_records_history(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.submitted) as sig:
        submit(qtbot, w, "print(1)")
    assert sig.args == ["print(1)"]
    assert w.history() == ["print(1)"]


def test_input_blocked_until_show_prompt(qtbot):
    w = make(qtbot)
    submit(qtbot, w, "a")
    spy = QSignalSpy(w.submitted)
    type_text(qtbot, w, "zzz")
    qtbot.keyClick(w, Qt.Key.Key_Return)
    assert "zzz" not in w.toPlainText()
    assert len(spy) == 0
    w.show_prompt()
    type_text(qtbot, w, "b")
    assert w.toPlainText().endswith(PROMPT + "b")


def test_continuation_prompt(qtbot):
    w = make(qtbot)
    submit(qtbot, w, "if x:")
    w.show_prompt(continuation=True)
    assert w.toPlainText().endswith("\n... ")
    type_text(qtbot, w, "y")
    assert w.toPlainText().endswith("... y")


def test_backspace_at_prompt_start_does_nothing(qtbot):
    w = make(qtbot)
    qtbot.keyClick(w, Qt.Key.Key_Backspace)
    qtbot.keyClick(w, Qt.Key.Key_Backspace)
    assert w.toPlainText() == PROMPT


def test_backspace_deletes_typed_text_only(qtbot):
    w = make(qtbot)
    type_text(qtbot, w, "ab")
    for _ in range(5):
        qtbot.keyClick(w, Qt.Key.Key_Backspace)
    assert w.toPlainText() == PROMPT


def test_home_goes_to_prompt_end(qtbot):
    w = make(qtbot)
    type_text(qtbot, w, "abc")
    qtbot.keyClick(w, Qt.Key.Key_Home)
    assert w.textCursor().positionInBlock() == len(PROMPT)
    qtbot.keyClick(w, Qt.Key.Key_Delete)
    assert w.toPlainText() == PROMPT + "bc"


def test_left_arrow_cannot_enter_prompt(qtbot):
    w = make(qtbot)
    type_text(qtbot, w, "a")
    for _ in range(6):
        qtbot.keyClick(w, Qt.Key.Key_Left)
    assert w.textCursor().positionInBlock() == len(PROMPT)


def test_cursor_clamped_when_moved_above(qtbot):
    w = make(qtbot)
    w.print_info("old output")
    cur = w.textCursor()
    cur.setPosition(0)
    w.setTextCursor(cur)
    type_text(qtbot, w, "x")
    assert w.toPlainText() == "old output\n" + PROMPT + "x"


def test_mouse_click_above_then_typing_goes_to_input(qtbot):
    w = make(qtbot)
    w.print_info("old output")
    top = QTextCursor(w.document())
    qtbot.mouseClick(w.viewport(), Qt.MouseButton.LeftButton, pos=w.cursorRect(top).center())
    type_text(qtbot, w, "x")
    assert w.toPlainText() == "old output\n" + PROMPT + "x"


def test_select_all_then_type_keeps_history(qtbot):
    w = make(qtbot)
    w.print_info("old output")
    type_text(qtbot, w, "abc")
    w.selectAll()
    type_text(qtbot, w, "x")
    assert w.toPlainText() == "old output\n" + PROMPT + "x"


def test_select_all_delete_keeps_history(qtbot):
    w = make(qtbot)
    w.print_info("old output")
    type_text(qtbot, w, "abc")
    w.selectAll()
    qtbot.keyClick(w, Qt.Key.Key_Delete)
    assert w.toPlainText() == "old output\n" + PROMPT


def test_history_up_down_and_restore_pending(qtbot):
    w = make(qtbot)
    submit(qtbot, w, "one")
    w.show_prompt()
    submit(qtbot, w, "two")
    w.show_prompt()
    type_text(qtbot, w, "dra")
    qtbot.keyClick(w, Qt.Key.Key_Up)
    assert w.toPlainText().endswith(PROMPT + "two")
    qtbot.keyClick(w, Qt.Key.Key_Up)
    assert w.toPlainText().endswith(PROMPT + "one")
    qtbot.keyClick(w, Qt.Key.Key_Up)
    assert w.toPlainText().endswith(PROMPT + "one")
    qtbot.keyClick(w, Qt.Key.Key_Down)
    assert w.toPlainText().endswith(PROMPT + "two")
    qtbot.keyClick(w, Qt.Key.Key_Down)
    assert w.toPlainText().endswith(PROMPT + "dra")


def test_paste_multiline_submits_each_line(qtbot):
    w = make(qtbot)
    got = []
    w.submitted.connect(got.append)
    w.submitted.connect(lambda _line: w.show_prompt())
    mime = QMimeData()
    mime.setText("a = 1\nb = 2\nprint(a + b)")
    w.insertFromMimeData(mime)
    assert got == ["a = 1", "b = 2", "print(a + b)"]


def test_paste_single_line_stays_in_input(qtbot):
    w = make(qtbot)
    mime = QMimeData()
    mime.setText("abc")
    w.insertFromMimeData(mime)
    assert w.toPlainText() == PROMPT + "abc"


def test_output_goes_above_prompt_keeping_input(qtbot):
    w = make(qtbot)
    type_text(qtbot, w, "typed")
    w.append_output("hello\n")
    assert w.toPlainText() == "hello\n" + PROMPT + "typed"
    type_text(qtbot, w, "!")
    assert w.toPlainText() == "hello\n" + PROMPT + "typed!"
    qtbot.keyClick(w, Qt.Key.Key_Backspace)
    assert w.toPlainText() == "hello\n" + PROMPT + "typed"


def test_output_without_trailing_newline_gets_one_above_prompt(qtbot):
    w = make(qtbot)
    w.append_output("a")
    w.append_output("b")
    assert w.toPlainText() == "a\nb\n" + PROMPT


def test_output_without_prompt_appends_at_end(qtbot):
    w = make(qtbot)
    submit(qtbot, w, "x")
    w.append_output("out\n")
    assert w.toPlainText() == PROMPT + "x\nout\n"
    w.show_prompt()
    assert w.toPlainText() == PROMPT + "x\nout\n" + PROMPT


def _color_at(w, text):
    pos = w.toPlainText().index(text)
    cur = QTextCursor(w.document())
    cur.setPosition(pos + 1)
    return cur.charFormat().foreground().color()


def test_stderr_is_red_and_info_is_muted(qtbot):
    w = make(qtbot)
    w.append_output("boom\n", "stderr")
    w.append_output("fine\n", "stdout")
    w.print_info("note")
    red = _color_at(w, "boom")
    assert red.red() > 150 and red.green() < 120 and red.blue() < 120
    assert _color_at(w, "fine") != red
    muted = _color_at(w, "note")
    assert muted != red and muted != _color_at(w, "fine")


def test_traceback_link_click_emits_location(qtbot):
    w = make(qtbot)
    w.append_output('  File "/x/y.py", line 12, in f\n', "stderr")
    cur = QTextCursor(w.document())
    cur.setPosition(w.toPlainText().index("y.py"))
    with qtbot.waitSignal(w.location_activated) as sig:
        qtbot.mouseClick(w.viewport(), Qt.MouseButton.LeftButton, pos=w.cursorRect(cur).center())
    assert sig.args == ["/x/y.py", 12]


def test_plain_click_does_not_emit_location(qtbot):
    w = make(qtbot)
    w.append_output("hello world\n")
    spy = QSignalSpy(w.location_activated)
    cur = QTextCursor(w.document())
    cur.setPosition(2)
    qtbot.mouseClick(w.viewport(), Qt.MouseButton.LeftButton, pos=w.cursorRect(cur).center())
    assert len(spy) == 0


def _wheel(w, dy, mods):
    ev = QWheelEvent(
        QPointF(5, 5),
        QPointF(w.mapToGlobal(QPoint(5, 5))),
        QPoint(0, 0),
        QPoint(0, dy),
        Qt.MouseButton.NoButton,
        mods,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(w.viewport(), ev)


def test_ctrl_wheel_emits_zoom(qtbot):
    w = make(qtbot)
    got = []
    w.zoom_requested.connect(got.append)
    _wheel(w, 120, Qt.KeyboardModifier.ControlModifier)
    _wheel(w, -120, Qt.KeyboardModifier.ControlModifier)
    _wheel(w, 120, Qt.KeyboardModifier.NoModifier)
    assert got == [1, -1]


def test_set_font_size(qtbot):
    w = make(qtbot)
    w.set_font_size(18)
    assert w.font().pointSize() == 18


def test_clear_console_keeps_prompt_and_typed_input(qtbot):
    w = make(qtbot)
    w.print_info("old")
    type_text(qtbot, w, "abc")
    w.clear_console()
    assert w.toPlainText() == PROMPT + "abc"
    type_text(qtbot, w, "z")
    assert w.toPlainText() == PROMPT + "abcz"
    qtbot.keyClick(w, Qt.Key.Key_Backspace)
    for _ in range(6):
        qtbot.keyClick(w, Qt.Key.Key_Backspace)
    assert w.toPlainText() == PROMPT


def test_option_backspace_cannot_eat_prompt(qtbot):
    w = make(qtbot)
    type_text(qtbot, w, "ab")
    qtbot.keyClick(w, Qt.Key.Key_Backspace, Qt.KeyboardModifier.AltModifier)
    qtbot.keyClick(w, Qt.Key.Key_Backspace, Qt.KeyboardModifier.AltModifier)
    assert w.toPlainText() == PROMPT


def test_pasted_lines_wait_for_prompt_between_submissions(qtbot):
    w = make(qtbot)
    got = []
    w.submitted.connect(got.append)
    mime = QMimeData()
    mime.setText("a\nb\n")
    w.insertFromMimeData(mime)
    assert got == ["a"]
    w.show_prompt()
    assert got == ["a", "b"]
    w.show_prompt()
    assert got == ["a", "b"]


def test_clear_console_without_prompt_is_empty(qtbot):
    w = make(qtbot)
    submit(qtbot, w, "x")
    w.clear_console()
    assert w.toPlainText() == ""


def test_set_input_enabled_false_blocks_typing(qtbot):
    w = make(qtbot)
    w.set_input_enabled(False)
    type_text(qtbot, w, "abc")
    assert w.toPlainText() == PROMPT
    w.set_input_enabled(True)
    type_text(qtbot, w, "abc")
    assert w.toPlainText() == PROMPT + "abc"


def test_background_follows_the_application_theme(qtbot):
    # No colours of its own: the window's palette makes it dark or light like the editor.
    w = make(qtbot)
    assert w.palette().base().color() == QApplication.palette().base().color()
