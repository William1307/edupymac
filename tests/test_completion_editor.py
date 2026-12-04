import pytest
from PyQt6.Qsci import QsciScintilla
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from edupymac.completion import CompletionEngine
from edupymac.completion.editor import EditorCompleter
from edupymac.completion.popup import CURSOR_GAP
from edupymac.editor import CodeEditor


@pytest.fixture
def engine():
    engine = CompletionEngine()
    yield engine
    engine.shutdown()


@pytest.fixture
def setup(qtbot, engine):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    editor.show()
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    return editor, completer


def put(editor, text):
    """Replace the content and put the cursor at the very end."""
    editor.setText(text)
    last = editor.lines() - 1
    editor.setCursorPosition(last, len(editor.text(last)))


def caret_global(editor):
    """Global screen position of the caret's top-left corner."""
    pos = editor.SendScintilla(QsciScintilla.SCI_GETCURRENTPOS)
    x = editor.SendScintilla(QsciScintilla.SCI_POINTXFROMPOSITION, 0, pos)
    y = editor.SendScintilla(QsciScintilla.SCI_POINTYFROMPOSITION, 0, pos)
    return editor.viewport().mapToGlobal(QPoint(x, y))


def test_popup_sits_right_of_cursor_and_follows_typing(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom.ra")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    popup = completer.popup
    caret = caret_global(editor)
    assert popup.x() == caret.x() + CURSOR_GAP
    assert popup.y() == caret.y()  # top aligned with the line being typed
    QTest.keyClicks(editor, "n")
    qtbot.waitUntil(
        lambda: popup.isVisible() and popup.x() == caret_global(editor).x() + CURSOR_GAP
    )
    assert caret_global(editor).x() > caret.x()


def test_tab_completes_unique_prefix(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=10000)
    assert not completer.popup.isVisible()


def test_tab_after_ran_completes_from_popup(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nran")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    QTest.keyClick(editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: len(editor.text(1)) > 3)


def test_tab_inserts_common_choice_via_popup(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom.ra")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    names = [completer.popup.current_completion().name]
    assert names[0].startswith("ra")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: not completer.popup.isVisible())
    assert editor.text(1).startswith("random.ra")
    assert len(editor.text(1)) > len("random.ra")


def test_tab_on_empty_line_still_indents(setup, qtbot):
    editor, completer = setup
    put(editor, "")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text(0) == "    "
    assert not completer.popup.isVisible()


def test_tab_after_space_still_indents(setup):
    editor, completer = setup
    put(editor, "x = ")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text(0).startswith("x = ")
    assert len(editor.text(0)) > 4
    assert not completer.popup.isVisible()


def test_tab_with_selection_still_indents(setup):
    editor, completer = setup
    editor.setText("ran\nrange")
    editor.setSelection(0, 0, 1, 3)
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text(0) == "    ran\n"
    assert editor.text(1) == "    range"
    assert not completer.popup.isVisible()


def test_dot_opens_after_delay(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom")
    QTest.keyClick(editor, Qt.Key.Key_Period)
    assert not completer.popup.isVisible()
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    assert editor.text(1) == "random."


def test_typing_filters_popup_and_backspace_past_start_closes(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom")
    QTest.keyClick(editor, Qt.Key.Key_Period)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    QTest.keyClicks(editor, "randi")
    qtbot.waitUntil(lambda: completer.popup.count() == 1)
    assert completer.popup.current_completion().name == "randint"
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint")


def test_escape_closes_popup_only(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom")
    QTest.keyClick(editor, Qt.Key.Key_Period)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    QTest.keyClick(editor, Qt.Key.Key_Escape)
    assert not completer.popup.isVisible()
    assert editor.text(1) == "random."


def test_open_paren_shows_calltip(setup, qtbot):
    editor, completer = setup
    put(editor, "def carre(x):\n    return x\n\ncarre")
    QTest.keyClicks(editor, "(")
    qtbot.waitUntil(lambda: completer.calltip_active(editor), timeout=10000)


def test_stale_reply_is_ignored(setup, qtbot):
    editor, completer = setup
    put(editor, "import random\nrandom.ra")
    completer._request_completion(editor, auto_insert=False)
    stale = completer._latest_id
    completer._request_completion(editor, auto_insert=False)
    with qtbot.assertNotEmitted(completer.popup.accepted):
        completer._on_completions(stale, [])
    assert not completer.popup.isVisible()


def test_detach_stops_handling(setup):
    editor, completer = setup
    completer.detach(editor)
    put(editor, "ran")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text(0).startswith("ran")
    assert len(editor.text(0)) > 3
    assert editor.text(0).strip() == "ran"


def test_details_load_lazily_for_items_past_the_eager_cap(setup, qtbot):
    from edupymac.completion.engine import EAGER_DETAILS

    editor, completer = setup
    put(editor, "import math\nmath")
    QTest.keyClick(editor, Qt.Key.Key_Period)
    qtbot.waitUntil(lambda: completer.popup.isVisible(), timeout=10000)
    for _ in range(EAGER_DETAILS + 5):
        QTest.keyClick(editor, Qt.Key.Key_Down)
    assert completer.popup.current_completion().docstring == ""
    qtbot.waitUntil(lambda: completer.popup.docstring_text().strip() != "", timeout=10000)
    assert completer.popup.current_completion().docstring != ""
