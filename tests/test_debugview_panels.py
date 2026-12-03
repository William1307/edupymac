"""CallStackPanel and WatchesPanel."""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from edupymac.debugview import CallStackPanel, WatchesPanel

FRAMES = [
    {"file": "/a/main.py", "line": 12, "function": "<module>"},
    {"file": "/a/lib.py", "line": 3, "function": "carre"},
]


def rows(panel):
    return [
        [panel.topLevelItem(i).text(c) for c in range(panel.columnCount())]
        for i in range(panel.topLevelItemCount())
    ]


# ---------------------------------------------------------------- call stack
def test_call_stack_headers_and_current_frame_on_top_selected(qtbot):
    panel = CallStackPanel()
    qtbot.addWidget(panel)
    assert [panel.headerItem().text(c) for c in range(3)] == ["Fonction", "Fichier", "Ligne"]
    panel.set_frames(FRAMES)
    assert rows(panel) == [["carre", "lib.py", "3"], ["<module>", "main.py", "12"]]
    assert panel.currentItem() is panel.topLevelItem(0)


def test_call_stack_set_frames_replaces_and_clear_empties(qtbot):
    panel = CallStackPanel()
    qtbot.addWidget(panel)
    panel.set_frames(FRAMES)
    panel.set_frames(FRAMES[:1])
    assert rows(panel) == [["<module>", "main.py", "12"]]
    panel.clear_frames()
    assert panel.topLevelItemCount() == 0


def test_call_stack_double_click_emits_full_path_and_line(qtbot):
    panel = CallStackPanel()
    qtbot.addWidget(panel)
    panel.set_frames(FRAMES)
    with qtbot.waitSignal(panel.frame_activated) as blocker:
        panel.itemDoubleClicked.emit(panel.topLevelItem(1), 0)
    assert blocker.args == ["/a/main.py", 12]


def test_call_stack_enter_activates_the_current_frame(qtbot):
    panel = CallStackPanel()
    qtbot.addWidget(panel)
    panel.show()
    panel.set_frames(FRAMES)
    panel.setFocus()
    with qtbot.waitSignal(panel.frame_activated) as blocker:
        QTest.keyClick(panel, Qt.Key.Key_Return)
    assert blocker.args == ["/a/lib.py", 3]


# ---------------------------------------------------------------- watches
def make_watches(qtbot):
    panel = WatchesPanel()
    qtbot.addWidget(panel)
    panel.show()
    return panel


def add(panel, text):
    panel._edit.setText(text)
    panel._add_button.click()


def test_watches_widgets_texts(qtbot):
    panel = make_watches(qtbot)
    assert panel._edit.placeholderText() == "Expression à surveiller"
    assert panel._add_button.text() == "Ajouter"
    assert panel._remove_button.text() == "Supprimer"
    assert [panel._tree.headerItem().text(c) for c in range(2)] == ["Expression", "Valeur"]


def test_watches_add_by_button_and_enter(qtbot):
    panel = make_watches(qtbot)
    with qtbot.waitSignal(panel.expressions_changed) as blocker:
        add(panel, "2*k")
    assert blocker.args == [["2*k"]]
    assert panel._edit.text() == ""
    panel._edit.setText("k+1")
    QTest.keyClick(panel._edit, Qt.Key.Key_Return)
    assert panel.expressions() == ["2*k", "k+1"]


def test_watches_ignore_blank_and_duplicate(qtbot):
    panel = make_watches(qtbot)
    add(panel, "   ")
    add(panel, "k")
    add(panel, "k")
    assert panel.expressions() == ["k"]


def test_watches_set_values_matched_by_expression(qtbot):
    panel = make_watches(qtbot)
    add(panel, "a")
    add(panel, "b")
    panel.set_values([{"expr": "b", "repr": "2"}, {"expr": "a", "repr": "<erreur: NameError>"}])
    assert rows_of(panel) == [["a", "<erreur: NameError>"], ["b", "2"]]


def test_watches_clear_values_keeps_expressions(qtbot):
    panel = make_watches(qtbot)
    add(panel, "a")
    panel.set_values([{"expr": "a", "repr": "1"}])
    panel.clear_values()
    assert rows_of(panel) == [["a", ""]]
    assert panel.expressions() == ["a"]


def test_watches_remove_by_button(qtbot):
    panel = make_watches(qtbot)
    add(panel, "a")
    add(panel, "b")
    panel._tree.setCurrentItem(panel._tree.topLevelItem(0))
    with qtbot.waitSignal(panel.expressions_changed) as blocker:
        panel._remove_button.click()
    assert blocker.args == [["b"]]


def test_watches_remove_by_delete_and_backspace(qtbot):
    panel = make_watches(qtbot)
    for e in ("a", "b", "c"):
        add(panel, e)
    panel._tree.setFocus()
    panel._tree.setCurrentItem(panel._tree.topLevelItem(0))
    QTest.keyClick(panel._tree, Qt.Key.Key_Delete)
    assert panel.expressions() == ["b", "c"]
    panel._tree.setCurrentItem(panel._tree.topLevelItem(1))
    QTest.keyClick(panel._tree, Qt.Key.Key_Backspace)
    assert panel.expressions() == ["b"]


def test_watches_remove_without_selection_does_nothing(qtbot):
    panel = make_watches(qtbot)
    add(panel, "a")
    panel._tree.setCurrentItem(None)
    panel._tree.clearSelection()
    panel._remove_button.click()
    assert panel.expressions() == ["a"]


def rows_of(panel):
    tree = panel._tree
    return [
        [tree.topLevelItem(i).text(0), tree.topLevelItem(i).text(1)]
        for i in range(tree.topLevelItemCount())
    ]
