from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from edupymac.completion import Completion
from edupymac.completion.popup import CompletionPopup

ITEMS = [
    Completion("randint", "ndint", "function", "randint(a, b)", "Return a random integer."),
    Completion("random", "om", "function", "random()", "Return a float."),
    Completion("randrange", "ndrange", "function", "randrange(stop)", "Pick from range."),
]


def make(qtbot, items=ITEMS):
    popup = CompletionPopup()
    qtbot.addWidget(popup)
    popup.show_completions(list(items), QPoint(10, 10))
    return popup


def test_shows_items_and_first_is_selected(qtbot):
    popup = make(qtbot)
    assert popup.isVisible()
    assert popup.current_completion() == ITEMS[0]


def test_down_and_up_navigate(qtbot):
    popup = make(qtbot)
    QTest.keyClick(popup, Qt.Key.Key_Down)
    assert popup.current_completion() == ITEMS[1]
    QTest.keyClick(popup, Qt.Key.Key_Up)
    assert popup.current_completion() == ITEMS[0]


def test_docstring_pane_follows_selection(qtbot):
    popup = make(qtbot)
    assert "random integer" in popup.docstring_text()
    QTest.keyClick(popup, Qt.Key.Key_Down)
    assert "float" in popup.docstring_text()


def test_enter_accepts(qtbot):
    popup = make(qtbot)
    QTest.keyClick(popup, Qt.Key.Key_Down)
    with qtbot.waitSignal(popup.accepted) as blocker:
        QTest.keyClick(popup, Qt.Key.Key_Return)
    assert blocker.args == [ITEMS[1]]
    assert not popup.isVisible()


def test_tab_accepts(qtbot):
    popup = make(qtbot)
    with qtbot.waitSignal(popup.accepted) as blocker:
        QTest.keyClick(popup, Qt.Key.Key_Tab)
    assert blocker.args == [ITEMS[0]]


def test_escape_closes_without_accepting(qtbot):
    popup = make(qtbot)
    with qtbot.assertNotEmitted(popup.accepted):
        QTest.keyClick(popup, Qt.Key.Key_Escape)
    assert not popup.isVisible()


def test_filter_narrows_list(qtbot):
    popup = make(qtbot)
    popup.filter("randr")
    assert popup.isVisible()
    assert popup.current_completion() == ITEMS[2]
    assert popup.count() == 1


def test_filter_closes_when_nothing_matches(qtbot):
    popup = make(qtbot)
    popup.filter("zzz")
    assert not popup.isVisible()


def test_empty_items_do_not_show(qtbot):
    popup = CompletionPopup()
    qtbot.addWidget(popup)
    popup.show_completions([], QPoint(0, 0))
    assert not popup.isVisible()
