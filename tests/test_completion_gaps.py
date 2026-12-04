"""Completion behaviour that mutation testing found unpinned (see the round-2 hardening PR)."""

import pytest
from PyQt6.Qsci import QsciScintilla
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit, QVBoxLayout, QWidget

from edupymac.completion import CompletionEngine
from edupymac.completion import engine as engine_module
from edupymac.completion.console import ConsoleCompleter
from edupymac.completion.editor import DOT_DELAY_MS, EditorCompleter
from edupymac.completion.engine import EAGER_DETAILS, Completion, complete, completion_details
from edupymac.completion.popup import CompletionPopup
from edupymac.console import PROMPT, ConsoleWidget
from edupymac.editor import CodeEditor

WAIT_MS = 10_000


@pytest.fixture
def engine():
    e = CompletionEngine()
    yield e
    e.shutdown()


def drain(qtbot, engine):
    """Wait until the worker answered every earlier completion request (it answers in order)."""
    with qtbot.waitSignal(
        engine.completions_ready, timeout=WAIT_MS, check_params_cb=lambda i, _items: i == -1
    ):
        engine.request(-1, "", 1, 0)


def drain_signatures(qtbot, engine):
    with qtbot.waitSignal(
        engine.signature_ready, timeout=WAIT_MS, check_params_cb=lambda i, _text: i == -1
    ):
        engine.request_signature(-1, "", 1, 0)


def spy_requests(monkeypatch, engine):
    calls = []
    original = engine.request

    def spy(*args, **kwargs):
        calls.append(args)
        original(*args, **kwargs)

    monkeypatch.setattr(engine, "request", spy)
    return calls


def key_event(key):
    return QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier)


# --- shared engine (MainWindow shares one engine between the editor and the console) ----


@pytest.fixture
def window_like(qtbot, engine):
    """An editor and a console side by side, both completed by one shared engine."""
    host = QWidget()
    qtbot.addWidget(host)
    layout = QVBoxLayout(host)
    editor, console = CodeEditor(), ConsoleWidget()
    layout.addWidget(editor)
    layout.addWidget(console)
    host.show()
    console.show_prompt()
    editor_completer, console_completer = EditorCompleter(engine), ConsoleCompleter(engine)
    editor_completer.attach(editor)
    console_completer.attach(console)
    # Return the host too: without a Python reference it is collected with its children.
    return editor, editor_completer, console, console_completer, host


def test_editor_and_console_requests_never_take_each_others_replies(window_like, qtbot):
    editor, _ec, console, _cc, _host = window_like
    QTest.keyClicks(console, "pri")
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    QTest.keyClick(editor, Qt.Key.Key_Tab)  # both in flight at once
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=WAIT_MS)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)


def test_details_replies_for_the_console_do_not_reach_the_editor(window_like, qtbot):
    editor, editor_completer, console, console_completer, _host = window_like
    console_completer.set_namespace([])
    monkey_history(console, ["import random"])
    QTest.keyClicks(console, "random.")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(console_completer.popup.isVisible, timeout=WAIT_MS)
    for _ in range(EAGER_DETAILS + 1):  # past the eager cap: details load lazily
        QTest.keyClick(console, Qt.Key.Key_Down)
    name = console_completer.popup.current_completion().name
    qtbot.waitUntil(
        lambda: console_completer.popup.docstring_text().startswith(name), timeout=WAIT_MS
    )
    assert not editor_completer.popup.isVisible()


# --- EditorCompleter ---------------------------------------------------------------------


@pytest.fixture
def ed(qtbot, engine):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    editor.show()
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    return editor, completer


def put(editor, text):
    editor.setText(text)
    last = editor.lines() - 1
    editor.setCursorPosition(last, len(editor.text(last)))


def open_random_popup(qtbot, editor, completer):
    put(editor, "import random\nrandom.")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)


def test_editor_detach_while_a_request_is_pending(ed, qtbot, engine):
    editor, completer = ed
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    completer.detach(editor)
    drain(qtbot, engine)
    assert editor.text(1) == "random.randi"


def test_editor_detach_closes_the_popup_and_reattach_works(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    completer.detach(editor)
    assert not completer.popup.isVisible()
    completer.attach(editor)
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)


def test_editor_cursor_ends_after_the_inserted_completion(ed, qtbot):
    editor, _ = ed
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)
    assert editor.getCursorPosition() == (1, len("random.randint"))


def test_editor_navigation_keys_go_to_the_popup_not_the_editor(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    first = completer.popup.current_completion()
    QTest.keyClick(editor, Qt.Key.Key_Down)
    assert editor.getCursorPosition() == (1, len("random."))
    assert completer.popup.current_completion() != first


def test_editor_tab_after_an_open_paren_indents(ed, qtbot, engine, monkeypatch):
    editor, _ = ed
    calls = spy_requests(monkeypatch, engine)
    put(editor, "print(")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert calls == []


def test_editor_tab_right_after_a_dot_opens_the_list(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    assert completer.popup.count() > 1


def test_editor_popup_opens_below_the_line(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    pos = editor.positionFromLineIndex(1, len("random."))
    line_y = editor.SendScintilla(QsciScintilla.SCI_POINTYFROMPOSITION, 0, pos)
    assert completer.popup.pos().y() > editor.mapToGlobal(QPoint(0, line_y)).y()


def test_editor_typing_filters_and_backspace_to_the_word_start_keeps_the_list(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    everything = completer.popup.count()
    QTest.keyClicks(editor, "ra")
    qtbot.waitUntil(lambda: completer.popup.count() < everything, timeout=WAIT_MS)
    assert all(completer.popup._list.item(i).text().startswith("ra") for i in range(2))
    QTest.keyClick(editor, Qt.Key.Key_Backspace)
    QTest.keyClick(editor, Qt.Key.Key_Backspace)  # back to just after the dot
    qtbot.waitUntil(lambda: completer.popup.count() == everything, timeout=WAIT_MS)
    assert completer.popup.isVisible()


@pytest.mark.parametrize("key", [Qt.Key.Key_Left, Qt.Key.Key_Plus])
def test_editor_navigation_or_symbol_closes_the_list(ed, qtbot, key):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    QTest.keyClick(editor, key)
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_editor_focus_out_closes_the_list(qtbot, engine):
    host = QWidget()
    qtbot.addWidget(host)
    editor, other = CodeEditor(), QLineEdit()
    layout = QVBoxLayout(host)
    layout.addWidget(editor)
    layout.addWidget(other)
    host.show()
    QApplication.setActiveWindow(host)
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    qtbot.waitUntil(editor.hasFocus, timeout=WAIT_MS)
    open_random_popup(qtbot, editor, completer)
    # Offscreen Qt activates the popup despite WindowDoesNotAcceptFocus.
    QApplication.setActiveWindow(host)
    other.setFocus()
    editor.setFocus()  # back before the deferred check runs
    QApplication.processEvents()
    assert completer.popup.isVisible()
    other.setFocus()
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_editor_dot_completion_waits_250_ms_once(ed):
    _editor, completer = ed
    assert DOT_DELAY_MS == 250
    assert completer._dot_timer.interval() == DOT_DELAY_MS
    assert completer._dot_timer.isSingleShot()


@pytest.mark.parametrize("then", ["r", "home"])
def test_editor_dot_followed_by_more_typing_opens_nothing(ed, qtbot, engine, monkeypatch, then):
    editor, completer = ed
    put(editor, "import random\nrandom")
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClick(editor, Qt.Key.Key_Period)
    qtbot.waitUntil(completer._dot_timer.isActive, timeout=WAIT_MS)
    if then == "r":
        QTest.keyClick(editor, Qt.Key.Key_R)
    else:
        editor.setCursorPosition(1, 0)
    qtbot.waitUntil(lambda: not completer._dot_timer.isActive(), timeout=WAIT_MS)
    assert calls == []


def test_editor_dot_then_detach_opens_nothing(ed, qtbot, engine, monkeypatch):
    editor, completer = ed
    put(editor, "import random\nrandom")
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClick(editor, Qt.Key.Key_Period)
    qtbot.waitUntil(completer._dot_timer.isActive, timeout=WAIT_MS)
    completer.detach(editor)
    qtbot.waitUntil(lambda: not completer._dot_timer.isActive(), timeout=WAIT_MS)
    assert calls == []


def test_editor_reply_for_an_earlier_position_is_ignored(ed, qtbot):
    editor, _ = ed
    put(editor, "pri")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    put(editor, "import random\nrandom.randi")  # before the first reply arrives
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)


def test_editor_cursor_moved_before_the_reply_inserts_nothing(ed, qtbot, engine):
    editor, _ = ed
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    editor.setCursorPosition(0, 0)
    drain(qtbot, engine)
    assert editor.text() == "import random\nrandom.randi"


def test_editor_two_lazy_details_in_flight_each_land_on_their_item(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    for _ in range(EAGER_DETAILS):
        QTest.keyClick(editor, Qt.Key.Key_Down)
    QTest.keyClick(editor, Qt.Key.Key_Down)  # two lazy requests, sent back to back
    QTest.keyClick(editor, Qt.Key.Key_Down)
    second = completer.popup.current_completion().name
    qtbot.waitUntil(lambda: completer.popup.docstring_text() != "", timeout=WAIT_MS)
    assert second in completer.popup.docstring_text().split("\n")[0]
    QTest.keyClick(editor, Qt.Key.Key_Up)
    first = completer.popup.current_completion().name
    qtbot.waitUntil(lambda: completer.popup.docstring_text() != "", timeout=WAIT_MS)
    assert first in completer.popup.docstring_text().split("\n")[0]


# --- calltips ---------------------------------------------------------------------------


def spy_calltips(monkeypatch, editor):
    shown = []
    original = editor.SendScintilla

    def spy(message, *args):
        if message == QsciScintilla.SCI_CALLTIPSHOW:
            shown.append(args[1].decode("utf-8"))
        return original(message, *args)

    monkeypatch.setattr(editor, "SendScintilla", spy)
    return shown


def test_calltip_is_active_after_paren_and_closes_on_closing_paren(ed, qtbot):
    editor, completer = ed
    put(editor, "print")
    QTest.keyClick(editor, Qt.Key.Key_ParenLeft)
    qtbot.waitUntil(lambda: completer.calltip_active(editor), timeout=WAIT_MS)
    QTest.keyClick(editor, Qt.Key.Key_X)
    QApplication.processEvents()
    assert completer.calltip_active(editor)  # other keys keep it open
    QTest.keyClick(editor, Qt.Key.Key_ParenRight)
    qtbot.waitUntil(lambda: not completer.calltip_active(editor), timeout=WAIT_MS)


def test_no_calltip_for_an_unknown_function(ed, qtbot, engine, monkeypatch):
    editor, completer = ed
    shown = spy_calltips(monkeypatch, editor)
    put(editor, "zzz_inconnu")
    QTest.keyClick(editor, Qt.Key.Key_ParenLeft)
    QApplication.processEvents()
    drain_signatures(qtbot, engine)
    assert shown == []


def test_only_the_latest_calltip_is_shown(ed, qtbot, engine, monkeypatch):
    editor, _ = ed
    shown = spy_calltips(monkeypatch, editor)
    put(editor, "print")
    QTest.keyClick(editor, Qt.Key.Key_ParenLeft)
    QApplication.processEvents()  # the "(" handler sends the first request
    put(editor, "len")
    QTest.keyClick(editor, Qt.Key.Key_ParenLeft)
    QApplication.processEvents()
    drain_signatures(qtbot, engine)
    assert len(shown) == 1 and shown[0].startswith("len(")


def test_calltip_dropped_when_the_cursor_moved(ed, qtbot, engine, monkeypatch):
    editor, _ = ed
    shown = spy_calltips(monkeypatch, editor)
    put(editor, "print")
    QTest.keyClick(editor, Qt.Key.Key_ParenLeft)
    QApplication.processEvents()
    editor.setCursorPosition(0, 0)
    drain_signatures(qtbot, engine)
    assert shown == []


# --- ConsoleCompleter --------------------------------------------------------------------


@pytest.fixture
def con(qtbot, engine):
    console = ConsoleWidget()
    qtbot.addWidget(console)
    console.show()
    console.show_prompt()
    completer = ConsoleCompleter(engine)
    completer.attach(console)
    console.setFocus()
    return console, completer


def last_line(console):
    return console.document().lastBlock().text()


def monkey_history(console, lines):
    console.history = lambda: list(lines)


def open_console_popup(qtbot, console, completer, text="ra"):
    QTest.keyClicks(console, text)
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)


def test_console_from_imports_in_history_are_used(con, qtbot):
    console, _ = con
    monkey_history(console, ["from random import randint"])
    QTest.keyClicks(console, "randi")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> randint", timeout=WAIT_MS)


def test_console_detach_while_pending_then_reattach(con, qtbot, engine):
    console, completer = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    completer.detach(console)
    drain(qtbot, engine)
    assert last_line(console) == ">>> pri"
    completer.attach(console)
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=WAIT_MS)


def test_console_detach_closes_the_popup(con, qtbot):
    console, completer = con
    open_console_popup(qtbot, console, completer)
    completer.detach(console)
    assert not completer.popup.isVisible()


def test_console_tab_with_nothing_to_complete_types_a_tab(con, qtbot, engine):
    console, _ = con
    QTest.keyClick(console, Qt.Key.Key_Tab)
    drain(qtbot, engine)
    assert last_line(console) == PROMPT + "\t"


def test_console_tab_after_an_open_paren_types_a_tab(con, qtbot, engine, monkeypatch):
    console, _ = con
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClicks(console, "print(")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    assert calls == []
    assert last_line(console) == ">>> print(\t"


def test_console_tab_after_one_letter_completes(con, qtbot):
    console, completer = con
    QTest.keyClicks(console, "p")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)


def test_console_unique_completion_is_inserted_without_a_list(con, qtbot):
    console, completer = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=WAIT_MS)
    assert not completer.popup.isVisible()


def test_console_case_insensitive_match_inserts_no_garbage(con, qtbot, engine):
    console, completer = con
    QTest.keyClicks(console, "PRI")  # jedi offers "print": it does not start with "PRI"
    QTest.keyClick(console, Qt.Key.Key_Tab)
    drain(qtbot, engine)
    assert last_line(console) == ">>> PRI"


def test_console_typing_before_the_reply_drops_it(con, qtbot, engine):
    console, _ = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    QTest.keyClicks(console, "x")
    drain(qtbot, engine)
    assert last_line(console) == ">>> prix"


def test_console_reply_for_an_earlier_line_is_ignored(con, qtbot):
    console, _ = con
    monkey_history(console, ["import random"])
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    for _ in range(3):
        QTest.keyClick(console, Qt.Key.Key_Backspace)
    QTest.keyClicks(console, "random.randi")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> random.randint", timeout=WAIT_MS)


def test_console_typing_filters_the_list_from_the_word_start(con, qtbot):
    console, completer = con
    QTest.keyClicks(console, "x = ")
    open_console_popup(qtbot, console, completer, "r")  # range, ..., RecursionError, ...
    everything = completer.popup.count()
    QTest.keyClicks(console, "e")
    qtbot.waitUntil(lambda: 0 < completer.popup.count() < everything, timeout=WAIT_MS)
    assert completer.popup.current_completion().name.startswith("re")
    QTest.keyClick(console, Qt.Key.Key_Backspace)  # "r": case-sensitive, Recursion... hidden
    qtbot.waitUntil(lambda: completer.popup.count() > 2, timeout=WAIT_MS)
    assert completer.popup.count() < everything
    QTest.keyClick(console, Qt.Key.Key_Backspace)  # back to the word start: everything again
    qtbot.waitUntil(lambda: completer.popup.count() == everything, timeout=WAIT_MS)
    assert completer.popup.isVisible()
    QTest.keyClick(console, Qt.Key.Key_Backspace)  # past the word start
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


@pytest.mark.parametrize("key", [Qt.Key.Key_Left, Qt.Key.Key_Plus])
def test_console_navigation_or_symbol_closes_the_list(con, qtbot, key):
    console, completer = con
    open_console_popup(qtbot, console, completer)
    QTest.keyClick(console, key)
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_console_focus_out_closes_but_a_quick_refocus_keeps_the_list(qtbot, engine):
    host = QWidget()
    qtbot.addWidget(host)
    console, other = ConsoleWidget(), QLineEdit()
    layout = QVBoxLayout(host)
    layout.addWidget(console)
    layout.addWidget(other)
    host.show()
    QApplication.setActiveWindow(host)
    console.show_prompt()
    completer = ConsoleCompleter(engine)
    completer.attach(console)
    console.setFocus()
    qtbot.waitUntil(console.hasFocus, timeout=WAIT_MS)
    open_console_popup(qtbot, console, completer)
    # Offscreen Qt activates the popup despite WindowDoesNotAcceptFocus.
    QApplication.setActiveWindow(host)
    other.setFocus()
    console.setFocus()  # back before the deferred check runs
    QApplication.processEvents()
    assert completer.popup.isVisible()
    other.setFocus()
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_console_two_lazy_details_in_flight_each_land_on_their_item(con, qtbot):
    console, completer = con
    monkey_history(console, ["import random"])
    open_console_popup(qtbot, console, completer, "random.")
    for _ in range(EAGER_DETAILS + 2):
        QTest.keyClick(console, Qt.Key.Key_Down)
    second = completer.popup.current_completion().name
    qtbot.waitUntil(lambda: completer.popup.docstring_text() != "", timeout=WAIT_MS)
    assert second in completer.popup.docstring_text().split("\n")[0]
    QTest.keyClick(console, Qt.Key.Key_Up)
    first = completer.popup.current_completion().name
    qtbot.waitUntil(lambda: completer.popup.docstring_text() != "", timeout=WAIT_MS)
    assert first in completer.popup.docstring_text().split("\n")[0]


@pytest.mark.parametrize("widget", ["editor", "console"])
def test_resizing_an_attached_widget_still_lays_it_out(qtbot, engine, widget):
    target = CodeEditor() if widget == "editor" else ConsoleWidget()
    qtbot.addWidget(target)
    target.resize(300, 200)
    target.show()
    completer = EditorCompleter(engine) if widget == "editor" else ConsoleCompleter(engine)
    completer.attach(target)
    target.resize(600, 400)
    qtbot.waitUntil(lambda: target.viewport().width() > 400, timeout=WAIT_MS)


# --- engine ------------------------------------------------------------------------------


def test_extra_names_are_filtered_on_the_first_line_too():
    found = [c.name for c in complete("ab", 1, 2, extra_names=[("abc", "int"), ("zzz", "int")])]
    assert "abc" in found and "zzz" not in found


def test_extra_names_prefix_stops_at_a_symbol():
    names = [("abc", "int"), ("bzz", "int")]
    found = [c.name for c in complete("y = 1\nx+ab", 2, 4, extra_names=names)]
    assert "abc" in found and "bzz" not in found


def test_details_fall_back_to_empty_text_when_jedi_fails(monkeypatch):
    def boom(_completion):
        raise RuntimeError("jedi")

    monkeypatch.setattr(engine_module, "_first_signature", boom)
    signature, docstring = completion_details("import random\nrandom.randi", 2, 12, "randint")
    assert signature == "" and docstring.startswith("randint(")


def test_engine_ids_are_unique_across_callers(engine):
    ids = [engine.next_id() for _ in range(100)]
    assert len(set(ids)) == 100 and all(i > 0 for i in ids)


# --- popup -------------------------------------------------------------------------------


def items(*names):
    return [Completion(name=n, complete=n, type="function") for n in names]


@pytest.fixture
def popup(qtbot):
    p = CompletionPopup()
    qtbot.addWidget(p)
    return p


def test_popup_filter_and_details_before_anything_is_shown(popup):
    popup.filter("a")
    popup.set_details("a", "a()", "doc")
    assert popup.count() == 0


def test_popup_details_survive_filtering(popup):
    popup.show_completions(items("abc", "abd"), QPoint())
    popup.set_details("abc", "abc(x)", "Doc de abc.")
    popup.filter("ab")
    assert popup.current_completion().signature == "abc(x)"
    assert popup.docstring_text().startswith("abc(x)")


def test_popup_details_for_another_name_leave_the_current_one(popup):
    popup.show_completions(items("abc", "abd"), QPoint())
    popup.set_details("abd", "abd(y)", "doc")
    assert popup.current_completion().signature == ""
    popup.filter("abd")
    assert popup.current_completion().signature == "abd(y)"


def test_popup_details_after_the_list_emptied_are_harmless(popup):
    popup.show_completions(items("abc"), QPoint())
    popup.filter("zzz")
    popup.set_details("abc", "abc()", "doc")


def test_popup_empty_details_show_the_name(popup):
    popup.show_completions(items("abc"), QPoint())
    popup.set_details("abc", "", "")
    assert popup.docstring_text() == "abc"


def test_popup_new_list_requests_details_again(popup):
    requested = []
    popup.details_requested.connect(lambda c: requested.append(c.name))
    popup.show_completions(items("abc"), QPoint())
    popup.set_details("abc", "abc()", "doc")
    popup.show_completions(items("abc"), QPoint())  # a new list: details are stale
    assert requested == ["abc", "abc"]


def test_popup_empty_list_closes_an_open_popup(popup):
    popup.show_completions(items("abc"), QPoint())
    assert popup.isVisible()
    popup.show_completions([], QPoint())
    assert not popup.isVisible()


def test_popup_moves_to_the_given_position(popup):
    popup.show_completions(items("abc"), QPoint(123, 234))
    assert popup.pos() == QPoint(123, 234)


def test_popup_down_moves_one_row(popup):
    popup.show_completions(items("a", "b", "c", "d"), QPoint())
    popup.handle_key(key_event(Qt.Key.Key_Down))
    assert popup.current_completion().name == "b"
    popup.handle_key(key_event(Qt.Key.Key_Down))
    popup.handle_key(key_event(Qt.Key.Key_Up))
    assert popup.current_completion().name == "b"


def test_popup_never_takes_the_focus_from_the_editor(popup):
    flags = popup.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.FramelessWindowHint
    assert popup.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


def test_popup_info_sits_under_the_list(popup):
    popup.show_completions(
        [Completion(name="abc", complete="", type="function", signature="abc(x)")], QPoint()
    )
    list_box, info_box = popup._list.geometry(), popup._info.geometry()
    assert popup._list.isVisible() and popup._info.isVisible()
    assert list_box.bottom() < info_box.top()


def test_popup_escape_is_consumed(popup):
    popup.show_completions(items("a"), QPoint())
    assert popup.handle_key(key_event(Qt.Key.Key_Escape)) is True
    assert not popup.isVisible()


def test_popup_handles_keys_sent_to_it_directly(popup):
    popup.show_completions(items("a", "b"), QPoint())
    QTest.keyClick(popup, Qt.Key.Key_Down)
    assert popup.current_completion().name == "b"
    QTest.keyClick(popup, Qt.Key.Key_Escape)
    assert not popup.isVisible()


def test_popup_row_holds_just_the_name(popup):
    popup.show_completions([Completion(name="randint", complete="", type="function")], QPoint())
    assert popup._list.item(0).text() == "randint"


def test_popup_bolds_the_typed_part(popup):
    popup.show_completions([Completion(name="print", complete="nt", type="function")], QPoint())
    assert popup.typed_prefix() == "pri"
    popup.filter("prin")
    assert popup.typed_prefix() == "prin"


def test_popup_shows_only_a_short_summary():
    from edupymac.completion.popup import SUMMARY_MAX, summary

    head, text = summary("f", "f(x)", "f(x)\n\nFirst para\nwrapped.\n\nSecond para.")
    assert (head, text) == ("f(x)", "First para wrapped.")
    _, long = summary("g", "", "word " * 100)
    assert len(long) == SUMMARY_MAX and long.endswith("…")


# --- second pass: survivors of the re-run -----------------------------------------------


def test_editor_details_while_the_console_never_completed(window_like, qtbot):
    editor, editor_completer, _console, _cc, _host = window_like
    open_random_popup(qtbot, editor, editor_completer)
    for _ in range(EAGER_DETAILS + 1):  # a lazy details request, answered to both completers
        QTest.keyClick(editor, Qt.Key.Key_Down)
    name = editor_completer.popup.current_completion().name
    qtbot.waitUntil(
        lambda: editor_completer.popup.docstring_text().split("\n")[0].find(name) >= 0,
        timeout=WAIT_MS,
    )


def test_editor_detach_then_reattach_drops_the_pending_request(ed, qtbot, engine):
    editor, completer = ed
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    completer.detach(editor)
    completer.attach(editor)
    drain(qtbot, engine)
    assert editor.text(1) == "random.randi"


def test_editor_detaching_another_editor_keeps_the_pending_request(ed, qtbot):
    editor, completer = ed
    other = CodeEditor()
    qtbot.addWidget(other)
    completer.attach(other)
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    completer.detach(other)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)


def test_editor_backspace_past_the_word_start_closes(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    QTest.keyClick(editor, Qt.Key.Key_Backspace)  # removes the dot
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_editor_arrow_inside_the_typed_word_closes(ed, qtbot):
    editor, completer = ed
    open_random_popup(qtbot, editor, completer)
    QTest.keyClicks(editor, "ra")
    QTest.keyClick(editor, Qt.Key.Key_Left)  # still after the word start
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)


def test_console_details_while_the_editor_never_completed(window_like, qtbot):
    _editor, _ec, console, console_completer, _host = window_like
    monkey_history(console, ["import random"])
    open_console_popup(qtbot, console, console_completer, "random.")
    for _ in range(EAGER_DETAILS + 1):
        QTest.keyClick(console, Qt.Key.Key_Down)
    name = console_completer.popup.current_completion().name
    qtbot.waitUntil(
        lambda: console_completer.popup.docstring_text().split("\n")[0].find(name) >= 0,
        timeout=WAIT_MS,
    )


def test_console_tab_on_an_earlier_input_line_does_nothing(con, qtbot, engine, monkeypatch):
    console, _ = con
    QTest.keyClicks(console, "print")
    QTest.keyClick(console, Qt.Key.Key_Return)  # submitted: it becomes an old line
    console.show_prompt()
    assert console.document().blockCount() == 2
    cursor = console.textCursor()
    cursor.setPosition(len(PROMPT + "print"))  # end of the old line
    console.setTextCursor(cursor)
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClick(console, Qt.Key.Key_Tab)
    assert calls == []


def test_console_attach_twice_keeps_the_list(con, qtbot):
    console, completer = con
    open_console_popup(qtbot, console, completer)
    completer.attach(console)
    assert completer.popup.isVisible()


def test_console_attach_twice_keeps_the_pending_request(con, qtbot):
    console, completer = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    completer.attach(console)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=WAIT_MS)


def test_console_attaching_another_console_closes_the_list(con, qtbot):
    console, completer = con
    open_console_popup(qtbot, console, completer)
    other = ConsoleWidget()
    qtbot.addWidget(other)
    completer.attach(other)
    assert not completer.popup.isVisible()


def test_console_detach_then_reattach_drops_the_pending_request(con, qtbot, engine):
    console, completer = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    completer.detach(console)
    completer.attach(console)
    drain(qtbot, engine)
    assert last_line(console) == ">>> pri"


def test_console_tab_with_a_selection_completes_nothing(con, qtbot, engine, monkeypatch):
    console, _ = con
    QTest.keyClicks(console, "pri")
    cursor = console.textCursor()
    cursor.setPosition(len(PROMPT), cursor.MoveMode.KeepAnchor)
    console.setTextCursor(cursor)
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClick(console, Qt.Key.Key_Tab)
    assert calls == []


def test_console_word_at_the_start_of_the_line_filters_and_backspaces(con, qtbot):
    console, completer = con
    open_console_popup(qtbot, console, completer, "ra")  # raise, range
    QTest.keyClicks(console, "n")
    qtbot.waitUntil(lambda: completer.popup.count() == 1, timeout=WAIT_MS)
    for _ in range(3):  # back to the very start of the input: the list stays
        QTest.keyClick(console, Qt.Key.Key_Backspace)
    qtbot.waitUntil(lambda: completer.popup.count() == 2, timeout=WAIT_MS)
    assert completer.popup.isVisible()


def test_console_typing_on_before_the_reply_inserts_nothing(con, qtbot, engine):
    console, _ = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    QTest.keyClicks(console, "n")  # still a prefix of "print", but the reply is stale
    drain(qtbot, engine)
    assert last_line(console) == ">>> prin"


def test_console_cursor_ends_after_the_inserted_completion(con, qtbot):
    console, _ = con
    QTest.keyClicks(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=WAIT_MS)
    assert console.textCursor().positionInBlock() == len(">>> print")


def test_console_moving_to_an_earlier_line_closes_the_list(con, qtbot):
    console, completer = con
    console.append_output("ligne de sortie")
    open_console_popup(qtbot, console, completer)
    cursor = console.textCursor()
    cursor.setPosition(3)  # inside the output line above the prompt
    console.setTextCursor(cursor)
    QTest.keyClick(console, Qt.Key.Key_Right)  # the list notices it is elsewhere
    qtbot.waitUntil(lambda: not completer.popup.isVisible(), timeout=WAIT_MS)
