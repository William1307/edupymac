"""Edge cases for the call stack and watches panels."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from test_debugview_panels import add, make_watches, rows

from edupymac.debugview import CallStackPanel


@pytest.fixture
def stack(qtbot):
    panel = CallStackPanel()
    qtbot.addWidget(panel)
    panel.show()
    return panel


# --- CallStackPanel ----------------------------------------------------------------------


def test_stack_with_no_frames_is_empty_and_enter_emits_nothing(stack):
    activated = []
    stack.frame_activated.connect(lambda p, n: activated.append((p, n)))
    stack.set_frames([])
    assert rows(stack) == [] and stack.currentItem() is None
    stack.setFocus()
    QTest.keyClick(stack, Qt.Key.Key_Return)
    assert activated == []


def test_stack_clear_frames_twice_is_harmless(stack):
    stack.clear_frames()
    stack.clear_frames()
    assert rows(stack) == []


def test_stack_shows_file_names_of_long_paths_but_emits_the_full_path(stack, qtbot):
    path = "/" + "/".join(f"dossier très long {i}" for i in range(30)) + "/mon programme.py"
    assert len(path) > 500
    stack.set_frames([{"file": path, "line": 7, "function": "<module>"}])
    assert rows(stack) == [["<module>", "mon programme.py", "7"]]
    with qtbot.waitSignal(stack.frame_activated) as blocker:
        stack.setFocus()
        QTest.keyClick(stack, Qt.Key.Key_Enter)
    assert blocker.args == [path, 7]


def test_stack_deep_recursion_puts_the_newest_frame_on_top(stack):
    frames = [{"file": "/a/r.py", "line": i, "function": f"f{i}"} for i in range(1, 1001)]
    stack.set_frames(frames)
    assert stack.topLevelItemCount() == 1000
    assert rows(stack)[0] == ["f1000", "r.py", "1000"]
    assert stack.currentItem() is stack.topLevelItem(0)


def test_stack_line_given_as_text_is_emitted_as_a_number(stack, qtbot):
    stack.set_frames([{"file": "/a/m.py", "line": "12", "function": "<module>"}])
    with qtbot.waitSignal(stack.frame_activated) as blocker:
        stack.setFocus()
        QTest.keyClick(stack, Qt.Key.Key_Return)
    assert blocker.args == ["/a/m.py", 12]


def test_stack_other_keys_still_navigate(stack):
    stack.set_frames(
        [
            {"file": "/a/m.py", "line": 1, "function": "<module>"},
            {"file": "/a/m.py", "line": 2, "function": "f"},
        ]
    )
    stack.setFocus()
    QTest.keyClick(stack, Qt.Key.Key_Down)
    assert stack.currentItem() is stack.topLevelItem(1)


# --- WatchesPanel ------------------------------------------------------------------------


def test_watches_set_values_with_an_empty_list_blanks_every_value(qtbot):
    panel = make_watches(qtbot)
    add(panel, "k")
    panel.set_values([{"expr": "k", "repr": "1"}])
    panel.set_values([])
    assert panel._tree.topLevelItem(0).text(1) == ""


def test_watches_set_and_clear_values_with_no_expressions(qtbot):
    panel = make_watches(qtbot)
    panel.set_values([{"expr": "inconnue", "repr": "1"}])
    panel.clear_values()
    assert panel.expressions() == []


def test_watches_show_a_huge_value_whole(qtbot):
    panel = make_watches(qtbot)
    add(panel, "s")
    big = "x" * 100_000  # the runner bounds reprs; the panel must not lose or crash on text
    panel.set_values([{"expr": "s", "repr": big}])
    assert panel._tree.topLevelItem(0).text(1) == big


def test_watches_strip_spaces_before_checking_duplicates(qtbot):
    panel = make_watches(qtbot)
    changes = []
    panel.expressions_changed.connect(changes.append)
    add(panel, "  k  ")
    add(panel, "k")
    assert panel.expressions() == ["k"]
    assert changes == [["k"]]


def test_watches_many_additions_keep_order_and_emit_each_time(qtbot):
    panel = make_watches(qtbot)
    changes = []
    panel.expressions_changed.connect(changes.append)
    for i in range(300):
        add(panel, f"k + {i}")
    assert panel.expressions() == [f"k + {i}" for i in range(300)]
    assert len(changes) == 300 and changes[-1] == panel.expressions()


def test_watches_values_match_even_with_duplicate_entries_in_the_event(qtbot):
    panel = make_watches(qtbot)
    add(panel, "k")
    panel.set_values([{"expr": "k", "repr": "1"}, {"expr": "k", "repr": "2"}])
    assert panel._tree.topLevelItem(0).text(1) == "2"
