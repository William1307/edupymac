from PyQt6.QtCore import Qt

from edupymac.panels.messages import MessagesPanel


def test_columns_and_rows(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    assert [p.headerItem().text(i) for i in range(3)] == ["Message", "Fichier", "Ligne"]
    p.add_message("Erreur de syntaxe", "/home/u/prog.py", 4)
    p.add_message("Sans lieu")
    assert p.topLevelItemCount() == 2
    first = [p.topLevelItem(0).text(c) for c in range(3)]
    assert first == ["Erreur de syntaxe", "prog.py", "4"]
    second = [p.topLevelItem(1).text(c) for c in range(3)]
    assert second == ["Sans lieu", "", ""]


def test_module_name_shown_without_brackets(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    p.add_message("Erreur", "<module1>", 2)
    assert p.topLevelItem(0).text(1) == "module1"


def test_row_without_location_emits_nothing_on_double_click(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    p.add_message("Sans lieu")
    item = p.topLevelItem(0)
    with qtbot.assertNotEmitted(p.location_activated):
        p.itemDoubleClicked.emit(item, 0)


def test_double_click_emits_path_and_line(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    p.add_message("Erreur", "/home/u/prog.py", 7)
    item = p.topLevelItem(0)
    with qtbot.waitSignal(p.location_activated, timeout=1000) as blocker:
        p.itemDoubleClicked.emit(item, 0)
    assert blocker.args == ["/home/u/prog.py", 7]


def test_return_emits_path_and_line(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    p.add_message("Erreur", "/home/u/prog.py", 7)
    p.setCurrentItem(p.topLevelItem(0))
    with qtbot.waitSignal(p.location_activated, timeout=1000) as blocker:
        qtbot.keyClick(p, Qt.Key.Key_Return)
    assert blocker.args == ["/home/u/prog.py", 7]


def test_clear_messages_empties_panel(qtbot):
    p = MessagesPanel()
    qtbot.addWidget(p)
    p.add_message("Erreur", "/home/u/prog.py", 7)
    p.clear_messages()
    assert p.topLevelItemCount() == 0
