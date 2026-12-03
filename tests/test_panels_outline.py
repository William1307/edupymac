from edupymac.panels.outline import OutlinePanel, parse_outline

SOURCE = """\
import os
from math import sqrt
from lycee import *

a = 1
x, y = 1, 2
a = 3

def f():
    pass

class C:
    def m(self):
        pass

    def n(self):
        pass

def g():
    pass
"""


def flat(nodes):
    return [(n.kind, n.name, n.line, [(c.kind, c.name, c.line) for c in n.children]) for n in nodes]


def test_empty_source_returns_empty_list():
    assert parse_outline("") == []


def test_no_groups_when_empty():
    nodes = parse_outline("def f():\n    pass\n")
    assert [n.kind for n in nodes] == ["function"]


def test_imports_group():
    nodes = parse_outline("import a\nfrom b import c\nfrom lycee import *\n")
    assert len(nodes) == 1
    group = nodes[0]
    assert (group.kind, group.name) == ("imports", "Imports")
    assert [(c.kind, c.name, c.line) for c in group.children] == [
        ("import", "a", 1),
        ("import", "b.c", 2),
        ("import", "lycee.*", 3),
    ]


def test_globals_deduplicated_first_line_wins_with_tuples():
    nodes = parse_outline(SOURCE)
    group = next(n for n in nodes if n.kind == "globals")
    assert group.name == "Globals"
    assert [(c.kind, c.name, c.line) for c in group.children] == [
        ("variable", "a", 5),
        ("variable", "x", 6),
        ("variable", "y", 6),
    ]


def test_functions_and_classes_in_order_with_methods():
    nodes = parse_outline(SOURCE)
    assert [n.kind for n in nodes] == ["imports", "globals", "function", "class", "function"]
    cls = nodes[3]
    assert (cls.name, cls.line) == ("C", 12)
    assert [(c.kind, c.name, c.line) for c in cls.children] == [
        ("method", "m", 13),
        ("method", "n", 16),
    ]
    assert [(n.name, n.line) for n in nodes if n.kind == "function"] == [("f", 9), ("g", 19)]


def test_syntax_error_returns_valid_part_and_never_raises():
    src = "import os\n\ndef f():\n    pass\n\ndef broken(:\n    pass\n"
    nodes = parse_outline(src)
    names = [n.name for n in nodes]
    assert "Imports" in names and "f" in names and "broken" not in names


def test_syntax_error_on_first_line_returns_empty():
    assert parse_outline("def (:\n") == []


def test_panel_builds_expanded_tree(qtbot):
    panel = OutlinePanel()
    qtbot.addWidget(panel)
    panel.set_source(SOURCE)
    labels = [panel.topLevelItem(i).text(0) for i in range(panel.topLevelItemCount())]
    assert labels == ["Imports", "Globals", "f", "C", "g"]
    assert all(panel.topLevelItem(i).isExpanded() for i in range(panel.topLevelItemCount()))
    assert panel.topLevelItem(3).child(0).text(0) == "m"


def test_panel_clear(qtbot):
    panel = OutlinePanel()
    qtbot.addWidget(panel)
    panel.set_source(SOURCE)
    panel.clear_outline()
    assert panel.topLevelItemCount() == 0


def test_activating_item_emits_line(qtbot):
    panel = OutlinePanel()
    qtbot.addWidget(panel)
    panel.set_source(SOURCE)
    item = panel.topLevelItem(3).child(1)
    with qtbot.waitSignal(panel.line_activated) as sig:
        panel.itemClicked.emit(item, 0)
    assert sig.args == [16]


def test_activating_group_does_not_emit(qtbot):
    panel = OutlinePanel()
    qtbot.addWidget(panel)
    panel.set_source(SOURCE)
    # Groups carry no line, so activating one must not jump anywhere.
    with qtbot.assertNotEmitted(panel.line_activated):
        panel.itemClicked.emit(panel.topLevelItem(0), 0)
