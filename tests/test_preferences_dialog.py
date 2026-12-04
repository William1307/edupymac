from PyQt6.QtWidgets import QDialogButtonBox, QLabel

from edupymac.preferences import Preferences, PreferencesDialog


def make(qtbot, prefs=None):
    dlg = PreferencesDialog(prefs or Preferences())
    qtbot.addWidget(dlg)
    return dlg


def test_title_and_labels(qtbot):
    dlg = make(qtbot)
    assert dlg.windowTitle() == "Options"
    labels = {lbl.text() for lbl in dlg.findChildren(QLabel)}
    assert "Taille de la police" in labels
    assert "Thème de l'éditeur" in labels
    assert "Nom de l'auteur (en-tête des nouveaux fichiers)" in labels


def test_round_trip(qtbot):
    src = Preferences(font_size=20, theme="clair", author="Mme Martin")
    assert make(qtbot, src).preferences() == src


def test_edited_values(qtbot):
    dlg = make(qtbot)
    dlg._font_size.setValue(18)
    dlg._theme.setCurrentIndex(2)
    dlg._author.setText("Paul")
    assert dlg.preferences() == Preferences(font_size=18, theme="clair", author="Paul")


def test_theme_choice_labels(qtbot):
    dlg = make(qtbot)
    labels = [dlg._theme.itemText(i) for i in range(dlg._theme.count())]
    assert labels == ["Automatique", "Sombre", "Clair"]


def test_cancel_keeps_input_object(qtbot):
    prefs = Preferences(font_size=15)
    dlg = make(qtbot, prefs)
    dlg._font_size.setValue(30)
    dlg.reject()
    assert prefs.font_size == 15
    assert dlg.result() == 0


def test_ok_and_cancel_buttons(qtbot):
    dlg = make(qtbot)
    box = dlg.findChild(QDialogButtonBox)
    assert box.button(QDialogButtonBox.StandardButton.Ok) is not None
    assert box.button(QDialogButtonBox.StandardButton.Cancel).text() == "Annuler"


def test_focus_theme(qtbot):
    dlg = make(qtbot)
    dlg.show()
    qtbot.waitExposed(dlg)
    dlg.focus_theme()
    qtbot.waitUntil(lambda: dlg._theme.hasFocus())
