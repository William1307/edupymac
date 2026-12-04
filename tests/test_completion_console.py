import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtTest import QTest

from edupymac.completion import CompletionEngine
from edupymac.completion.console import ConsoleCompleter
from edupymac.completion.popup import CURSOR_GAP
from edupymac.console import ConsoleWidget


@pytest.fixture
def engine():
    engine = CompletionEngine()
    yield engine
    engine.shutdown()


@pytest.fixture
def setup(qtbot, engine):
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


def type_text(console, text):
    QTest.keyClicks(console, text)


def drain(qtbot, completer):
    """Wait until the jedi worker has answered every earlier request (it answers in order)."""
    with qtbot.waitSignal(
        completer._engine.completions_ready,
        timeout=10000,
        check_params_cb=lambda request_id, _items: request_id == -1,
    ):
        completer._engine.request(-1, "", 1, 0)


def caret_global(console):
    """Global screen position of the caret's top-left corner."""
    rect = console.cursorRect()
    return console.viewport().mapToGlobal(rect.topLeft())


def test_popup_sits_right_of_cursor_and_follows_typing(setup, qtbot):
    console, completer = setup
    type_text(console, "import random")
    QTest.keyClick(console, Qt.Key.Key_Return)
    console.show_prompt()
    type_text(console, "ran")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    popup = completer.popup
    caret = caret_global(console)
    assert popup.x() == caret.x() + CURSOR_GAP
    assert popup.y() == caret.y()  # top aligned with the line being typed
    type_text(console, "d")
    qtbot.waitUntil(
        lambda: popup.isVisible() and popup.x() == caret_global(console).x() + CURSOR_GAP
    )
    assert caret_global(console).x() > caret.x()


def test_tab_completes_unique_name(setup, qtbot):
    console, completer = setup
    type_text(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=10000)


def test_tab_uses_imports_from_history(setup, qtbot):
    console, completer = setup
    type_text(console, "import random")
    QTest.keyClick(console, Qt.Key.Key_Return)
    console.show_prompt()
    type_text(console, "random.randi")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> random.randint", timeout=10000)


def test_tab_uses_namespace_names(setup, qtbot):
    console, completer = setup
    completer.set_namespace([{"name": "moyenne_des_notes", "type": "float"}])
    type_text(console, "moyenne_d")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> moyenne_des_notes", timeout=10000)


def test_tab_completes_in_continuation_prompt(setup, qtbot):
    console, completer = setup
    console.show_prompt(continuation=True)
    type_text(console, "    pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == "...     print", timeout=10000)


def test_multiple_matches_open_popup_then_enter_inserts(setup, qtbot):
    console, completer = setup
    type_text(console, "import random")
    QTest.keyClick(console, Qt.Key.Key_Return)
    console.show_prompt()
    type_text(console, "ran")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    QTest.keyClick(console, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: len(last_line(console)) > len(">>> ran"))
    assert console.history() == ["import random"]  # Enter went to the popup, not the console


def test_tab_with_nothing_to_complete_does_not_open_popup(setup, qtbot):
    console, completer = setup
    QTest.keyClick(console, Qt.Key.Key_Tab)
    drain(qtbot, completer)
    assert not completer.popup.isVisible()
    assert last_line(console).startswith(">>>")


def test_prompt_is_never_touched(setup, qtbot):
    console, completer = setup
    type_text(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print", timeout=10000)
    assert last_line(console).startswith(">>> ")


def test_cursor_in_middle_of_line_completes_before_cursor(setup, qtbot):
    console, completer = setup
    type_text(console, "pri + 1")
    cursor = console.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.Left, n=4)
    console.setTextCursor(cursor)
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> print + 1", timeout=10000)


def test_detach_stops_handling(setup, qtbot):
    console, completer = setup
    completer.detach(console)
    type_text(console, "pri")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    drain(qtbot, completer)
    assert not completer.popup.isVisible()
    assert last_line(console).startswith(">>> pri")
    assert "print" not in last_line(console)


def test_details_load_lazily_for_items_past_the_eager_cap(setup, qtbot):
    from edupymac.completion.engine import EAGER_DETAILS

    console, completer = setup
    type_text(console, "import math")
    QTest.keyClick(console, Qt.Key.Key_Return)
    console.show_prompt()
    type_text(console, "math.")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    for _ in range(EAGER_DETAILS + 5):
        QTest.keyClick(console, Qt.Key.Key_Down)
    qtbot.waitUntil(lambda: completer.popup.docstring_text().strip() != "", timeout=10000)
    assert completer.popup.current_completion().docstring != ""
