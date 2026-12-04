"""The completion list pops up by itself while typing a name, as in EduPython (PyScripter)."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from edupymac.completion import CompletionEngine
from edupymac.completion.console import ConsoleCompleter
from edupymac.completion.editor import EditorCompleter
from edupymac.console import ConsoleWidget
from edupymac.editor import CodeEditor

WAIT_MS = 10_000


@pytest.fixture
def engine():
    e = CompletionEngine()
    yield e
    e.shutdown()


@pytest.fixture
def ed(qtbot, engine):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    editor.show()
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    return editor, completer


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


def spy_requests(monkeypatch, engine):
    calls = []
    original = engine.request
    monkeypatch.setattr(engine, "request", lambda *a, **k: (calls.append(a), original(*a, **k)))
    return calls


def put(editor, text):
    editor.setText(text)
    last = editor.lines() - 1
    editor.setCursorPosition(last, len(editor.text(last)))


def names(popup):
    return [popup._list.item(i).data(Qt.ItemDataRole.UserRole).name for i in range(popup.count())]


def test_typing_prin_pops_up_print(ed, qtbot):
    editor, completer = ed
    QTest.keyClicks(editor, "prin")
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)
    assert "print" in names(completer.popup)
    assert editor.text() == "prin"  # nothing inserted by itself
    QTest.keyClick(editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: editor.text() == "print")


def test_popup_filters_as_typing_goes_on(ed, qtbot):
    editor, completer = ed
    put(editor, "import random\n")
    QTest.keyClicks(editor, "random.ra")
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)
    QTest.keyClicks(editor, "ndi")
    qtbot.waitUntil(lambda: names(completer.popup) == ["randint"])
    QTest.keyClick(editor, Qt.Key.Key_Escape)
    assert not completer.popup.isVisible()
    assert editor.text(1) == "random.randi"


@pytest.mark.parametrize(
    "before, typed",
    [
        ("", "p"),  # one letter only
        ("x = ", "12"),  # a number
        ("# ", "prin"),  # a comment
        ('s = "', "prin"),  # a string
        ("s = '''\n", "prin"),  # a triple-quoted string
    ],
)
def test_no_popup(ed, qtbot, engine, monkeypatch, before, typed):
    editor, completer = ed
    put(editor, before)
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClicks(editor, typed)
    qtbot.waitUntil(completer._dot_timer.isActive, timeout=WAIT_MS)
    qtbot.waitUntil(lambda: not completer._dot_timer.isActive(), timeout=WAIT_MS)
    assert calls == []
    assert not completer.popup.isVisible()


def test_no_popup_when_the_name_is_already_complete(ed, qtbot, engine):
    editor, completer = ed
    with qtbot.waitSignal(engine.completions_ready, timeout=WAIT_MS):
        QTest.keyClicks(editor, "print")
    assert not completer.popup.isVisible()


def test_typing_the_whole_name_closes_the_popup_so_enter_makes_a_new_line(ed, qtbot):
    editor, completer = ed
    QTest.keyClicks(editor, "prin")
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)
    QTest.keyClicks(editor, "t")
    qtbot.waitUntil(lambda: not completer.popup.isVisible())
    QTest.keyClick(editor, Qt.Key.Key_Return)
    assert editor.text() == "print\n"


def test_pause_after_tab_does_not_drop_the_tab_reply(ed, qtbot):
    editor, completer = ed
    put(editor, "prin")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    completer._on_dot_timeout()  # the typing pause ends before jedi answers Tab
    qtbot.waitUntil(lambda: editor.text() == "print", timeout=WAIT_MS)
    assert not completer.popup.isVisible()


def test_closing_the_editor_while_the_pause_runs_is_harmless(engine, qtbot):
    editor = CodeEditor()  # not qtbot.addWidget: the test deletes it, as closing a tab does
    editor.show()
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    QTest.keyClicks(editor, "prin")
    qtbot.waitUntil(completer._dot_timer.isActive)
    editor.deleteLater()
    qtbot.waitUntil(lambda: not completer._editors)
    qtbot.waitUntil(lambda: not completer._dot_timer.isActive(), timeout=WAIT_MS)
    assert not completer.popup.isVisible()


def test_console_typing_pops_up(con, qtbot):
    console, completer = con
    QTest.keyClicks(console, "prin")
    qtbot.waitUntil(completer.popup.isVisible, timeout=WAIT_MS)
    assert "print" in names(completer.popup)


@pytest.mark.parametrize("typed", ["p", "12", "# prin", "'prin"])
def test_console_no_popup(con, qtbot, engine, monkeypatch, typed):
    console, completer = con
    calls = spy_requests(monkeypatch, engine)
    QTest.keyClicks(console, typed)
    qtbot.waitUntil(completer._timer.isActive, timeout=WAIT_MS)
    qtbot.waitUntil(lambda: not completer._timer.isActive(), timeout=WAIT_MS)
    assert calls == []
