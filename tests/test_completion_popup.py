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


BARE = [Completion("alpha", "lpha", "function"), Completion("beta", "eta", "function")]


def test_selecting_item_without_details_requests_them(qtbot):
    popup = make(qtbot, BARE)
    with qtbot.waitSignal(popup.details_requested) as blocker:
        popup.show_completions(list(BARE), QPoint(10, 10))
    assert blocker.args == [BARE[0]]
    with qtbot.waitSignal(popup.details_requested) as blocker:
        QTest.keyClick(popup, Qt.Key.Key_Down)
    assert blocker.args == [BARE[1]]


def test_items_with_details_do_not_request(qtbot):
    popup = CompletionPopup()
    qtbot.addWidget(popup)
    with qtbot.assertNotEmitted(popup.details_requested):
        popup.show_completions(list(ITEMS), QPoint(0, 0))


def test_set_details_updates_pane_and_accepted_item(qtbot):
    popup = make(qtbot, BARE)
    popup.set_details("alpha", "alpha(x)", "Première lettre.")
    assert "Première lettre." in popup.docstring_text()
    assert "alpha(x)" in popup.docstring_text()
    with qtbot.waitSignal(popup.accepted) as blocker:
        QTest.keyClick(popup, Qt.Key.Key_Return)
    assert blocker.args[0].docstring == "Première lettre."


def test_set_details_for_other_item_leaves_pane_alone(qtbot):
    popup = make(qtbot, BARE)
    before = popup.docstring_text()
    popup.set_details("beta", "beta()", "Deuxième.")
    assert popup.docstring_text() == before
    QTest.keyClick(popup, Qt.Key.Key_Down)
    assert "Deuxième." in popup.docstring_text()


def test_type_labels_are_french():
    from edupymac.completion.popup import type_label

    assert type_label("function") == "fonction"
    assert type_label("statement") == ""
    assert type_label("unknown") == "unknown"


def test_doc_text_does_not_repeat_the_signature():
    from edupymac.completion.popup import doc_text

    sig = "getrandbits(k: int, /) -> int"
    assert (
        doc_text("getrandbits", sig, sig + "\n\nGenerates an int.") == sig + "\n\nGenerates an int."
    )
    assert doc_text("x", "", "") == "x"
