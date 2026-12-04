"""Outils menu, Sorties, Exemples, lycee help and Options inside MainWindow."""

from unittest import mock

from PyQt6.Qsci import QsciLexerPython
from PyQt6.QtWidgets import QDialog

from edupymac.learning import list_examples
from edupymac.preferences import Preferences
from edupymac.tools import OutputPanel


def test_sorties_dock_holds_the_output_panel(window):
    assert isinstance(window.docks["output"].widget(), OutputPanel)


def test_examples_menu_has_one_submenu_per_category(window):
    titles = [a.text() for a in window.menus["examples"].actions()]
    assert titles[:2] == ["Bases", "Lycée"]
    total = sum(len(a.menu().actions()) for a in window.menus["examples"].actions())
    assert total == len(list_examples())


def test_opening_an_example_makes_an_untitled_copy(window):
    example = list_examples()[0]
    editor = window.extras.open_example(example)
    assert editor.text() == example.read_text()
    assert window.editor_tabs.path_of(editor) is None
    assert not editor.isModified()


def test_lycee_help_dialog_opens_on_a_function(window):
    dialog = window.extras.open_lycee_help("moyenne")
    assert dialog.windowTitle() == "Aide lycee"
    assert dialog.isVisible()
    dialog.close()


def test_preferences_apply_font_theme_and_author(window, settings):
    editor = window.editing.new_file("Python")
    window.extras.apply_preferences(Preferences(font_size=20, theme="clair", author="Ada"))
    assert settings.font_size() == 20
    assert settings.theme() == "clair"
    assert editor.lexer().font(QsciLexerPython.Default).pointSize() == 20
    assert window.editing.new_file("Python").text().startswith("# Créé par Ada, le ")


def test_cancelled_preferences_change_nothing(window, settings):
    with mock.patch(
        "edupymac.extras.PreferencesDialog.exec", return_value=QDialog.DialogCode.Rejected
    ):
        assert not window.extras.open_preferences()
    assert settings.theme() == "automatique"


def test_missing_sqlite_browser_is_installed_by_one_reused_dialog(window):
    with (
        mock.patch("edupymac.extras.launch_sqlite_browser", return_value=False),
        mock.patch("edupymac.extras.SqliteInstallDialog") as dialog_class,
    ):
        window.commands["sqlite_browser"].trigger()
        window.commands["sqlite_browser"].trigger()
    dialog_class.assert_called_once_with(window)
    assert dialog_class.return_value.start.call_count == 2
    window.extras.shutdown()
    dialog_class.return_value.stop.assert_called_once_with()


def test_installed_sqlite_browser_just_launches(window):
    with (
        mock.patch("edupymac.extras.launch_sqlite_browser", return_value=True),
        mock.patch("edupymac.extras.SqliteInstallDialog") as dialog_class,
    ):
        window.commands["sqlite_browser"].trigger()
    dialog_class.assert_not_called()


def test_install_module_output_goes_to_sorties(window):
    window.extras.open_install_module()
    dialog = window.extras._dialogs["install_module"]
    dialog.output.emit("Successfully installed demo\n")
    assert "Successfully installed demo" in window.output_panel.toPlainText()
    dialog.close()
