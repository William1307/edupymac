"""BreakpointsPanel: rows, display names and activation."""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from edupymac.debugview import BreakpointsPanel

BREAKPOINTS = {
    "/a/main.py": {12, 3},
    "/a/lib.py": {7},
    "<module1>": {2},
}


def rows(panel):
    return [
        [panel.topLevelItem(i).text(c) for c in range(panel.columnCount())]
        for i in range(panel.topLevelItemCount())
    ]


def test_breakpoints_headers_and_no_root_decoration(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    assert [panel.headerItem().text(c) for c in range(2)] == ["Fichier", "Ligne"]
    assert not panel.rootIsDecorated()


def test_breakpoints_rows_sorted_by_file_then_line(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints(BREAKPOINTS)
    assert rows(panel) == [
        ["lib.py", "7"],
        ["main.py", "3"],
        ["main.py", "12"],
        ["module1", "2"],
    ]


def test_breakpoints_module_name_shown_without_brackets(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints({"<module1>": {5}})
    assert rows(panel) == [["module1", "5"]]


def test_breakpoints_set_replaces_and_empty_dict_clears(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints(BREAKPOINTS)
    panel.set_breakpoints({"/a/lib.py": {1}})
    assert rows(panel) == [["lib.py", "1"]]
    panel.set_breakpoints({})
    assert panel.topLevelItemCount() == 0


def test_breakpoints_clear_empties(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints(BREAKPOINTS)
    panel.clear_breakpoints()
    assert panel.topLevelItemCount() == 0


def test_breakpoints_double_click_emits_full_name_and_line(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints(BREAKPOINTS)
    with qtbot.waitSignal(panel.location_activated) as blocker:
        panel.itemDoubleClicked.emit(panel.topLevelItem(2), 0)
    assert blocker.args == ["/a/main.py", 12]


def test_breakpoints_double_click_on_module_emits_pseudo_name(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.set_breakpoints(BREAKPOINTS)
    with qtbot.waitSignal(panel.location_activated) as blocker:
        panel.itemDoubleClicked.emit(panel.topLevelItem(3), 0)
    assert blocker.args == ["<module1>", 2]


def test_breakpoints_return_activates_current_row(qtbot):
    panel = BreakpointsPanel()
    qtbot.addWidget(panel)
    panel.show()
    panel.set_breakpoints(BREAKPOINTS)
    panel.setCurrentItem(panel.topLevelItem(1))
    panel.setFocus()
    with qtbot.waitSignal(panel.location_activated) as blocker:
        QTest.keyClick(panel, Qt.Key.Key_Return)
    assert blocker.args == ["/a/main.py", 3]
