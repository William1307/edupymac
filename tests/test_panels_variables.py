from edupymac.panels.variables import VariablesPanel

ITEMS = [
    {"name": "x", "type": "int", "repr": "1"},
    {"name": "s", "type": "str", "repr": "'hi'"},
]


def test_columns_and_globals_root(qtbot):
    p = VariablesPanel()
    qtbot.addWidget(p)
    assert [p.headerItem().text(i) for i in range(3)] == ["Nom", "Type", "Valeur"]
    assert p.topLevelItemCount() == 1
    root = p.topLevelItem(0)
    assert root.text(0) == "globals"
    assert root.isExpanded()


def test_set_variables_fills_rows(qtbot):
    p = VariablesPanel()
    qtbot.addWidget(p)
    p.set_variables(ITEMS)
    root = p.topLevelItem(0)
    rows = [[root.child(i).text(c) for c in range(3)] for i in range(root.childCount())]
    assert rows == [["x", "int", "1"], ["s", "str", "'hi'"]]
    assert root.isExpanded()


def test_set_variables_replaces_content(qtbot):
    p = VariablesPanel()
    qtbot.addWidget(p)
    p.set_variables(ITEMS)
    p.set_variables([{"name": "z", "type": "float", "repr": "2.0"}])
    root = p.topLevelItem(0)
    assert root.childCount() == 1
    assert root.child(0).text(0) == "z"
    assert p.topLevelItemCount() == 1


def test_clear_variables_keeps_root(qtbot):
    p = VariablesPanel()
    qtbot.addWidget(p)
    p.set_variables(ITEMS)
    p.clear_variables()
    assert p.topLevelItemCount() == 1
    assert p.topLevelItem(0).childCount() == 0
    assert p.topLevelItem(0).isExpanded()
