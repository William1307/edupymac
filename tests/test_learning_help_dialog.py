from edupymac.learning import LyceeHelpDialog
from edupymac.learning.lycee_reference import LYCEE_FUNCTIONS


def make(qtbot):
    dlg = LyceeHelpDialog()
    qtbot.addWidget(dlg)
    return dlg


def names(dlg):
    return [dlg._list.item(i).text() for i in range(dlg._list.count())]


def test_title_and_full_list(qtbot):
    dlg = make(qtbot)
    assert dlg.windowTitle() == "Aide lycee"
    assert len(names(dlg)) == len(LYCEE_FUNCTIONS)


def test_search_filters_the_list(qtbot):
    dlg = make(qtbot)
    dlg._search.setText("mediane")
    found = names(dlg)
    assert "mediane" in found
    assert len(found) < len(LYCEE_FUNCTIONS)
    dlg._search.setText("")
    assert len(names(dlg)) == len(LYCEE_FUNCTIONS)


def test_select_shows_details(qtbot):
    dlg = make(qtbot)
    assert dlg.select("pgcd") is True
    assert dlg._list.currentItem().text() == "pgcd"
    assert "pgcd(a, b)" in dlg._details.toPlainText()


def test_select_unknown_returns_false(qtbot):
    assert make(qtbot).select("inexistante") is False


def test_select_clears_filter_when_needed(qtbot):
    dlg = make(qtbot)
    dlg._search.setText("zzzz")
    assert names(dlg) == []
    assert dlg.select("pgcd") is True
    assert "pgcd" in names(dlg)
