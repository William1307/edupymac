"""Debug panels behaviour that mutation testing found unpinned (see the round-2 PR)."""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit, QPushButton, QTreeWidget

from edupymac.debugview import WatchesPanel


def make_panel(qtbot):
    panel = WatchesPanel()
    qtbot.addWidget(panel)
    return panel


def add(panel, text):
    panel.findChild(QLineEdit).setText(text)
    next(b for b in panel.findChildren(QPushButton) if b.text() == "Ajouter").click()


def test_every_part_of_the_panel_is_shown(qtbot):
    panel = make_panel(qtbot)
    panel.show()
    parts = [
        panel.findChild(QLineEdit),
        panel.findChild(QTreeWidget),
        *panel.findChildren(QPushButton),
    ]
    assert len(parts) == 4 and all(p.isVisible() for p in parts)
    assert panel.findChild(QTreeWidget).columnCount() == 2


def test_arrow_keys_still_move_in_the_list(qtbot):
    panel = make_panel(qtbot)
    add(panel, "a")
    add(panel, "b")
    tree = panel.findChild(QTreeWidget)
    tree.setCurrentItem(tree.topLevelItem(0))
    QTest.keyClick(tree, Qt.Key.Key_Down)
    assert tree.currentItem() is tree.topLevelItem(1)


def test_remove_with_nothing_selected_changes_nothing(qtbot):
    panel = make_panel(qtbot)
    add(panel, "a")
    tree = panel.findChild(QTreeWidget)
    tree.clearSelection()
    tree.setCurrentItem(None)
    changes = []
    panel.expressions_changed.connect(changes.append)
    next(b for b in panel.findChildren(QPushButton) if b.text() == "Supprimer").click()
    assert changes == [] and panel.expressions() == ["a"]
