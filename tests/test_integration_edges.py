"""Edge cases for the leader glue: DebugController, ExtrasController, Settings, run state."""

import os
from unittest import mock

import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QDialog

from edupymac.editor.widget import _CURRENT_LINE_MARKER
from edupymac.learning import Example
from edupymac.preferences import Preferences
from edupymac.settings import MAX_FONT_SIZE, MIN_FONT_SIZE, Settings

WAIT_MS = 15_000


def _open(window, folder, text, name="prog.py"):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return window.editing.open_path(str(path))


def _pause(window, qtbot, trigger):
    with qtbot.waitSignal(window.running.client.paused, timeout=WAIT_MS) as blocker:
        trigger()
    return blocker.args[0]


def _finish(window, qtbot, trigger):
    with qtbot.waitSignal(window.running.client.finished, timeout=WAIT_MS) as blocker:
        trigger()
    return blocker.args[0]


# --- DebugController: empty input --------------------------------------------------------


def test_debug_with_no_document_open_does_nothing(live_window):
    with mock.patch.object(live_window.editor_tabs, "current_editor", return_value=None):
        assert live_window.debugging.debug_or_continue() is False
    assert live_window.running.client.state == "ready"


def test_debug_of_an_untitled_document_whose_save_is_cancelled(live_window):
    live_window.editing.new_file("Python")
    with mock.patch.object(live_window.editor_tabs, "save", return_value=False):
        assert live_window.debugging.debug_or_continue() is False
    assert live_window.running.client.state == "ready"


def test_run_to_cursor_without_a_saved_file_does_nothing(live_window):
    live_window.editing.new_file("Python")
    live_window.debugging.run_to_cursor()
    with mock.patch.object(live_window.editor_tabs, "current_editor", return_value=None):
        live_window.debugging.run_to_cursor()
    assert live_window.running.client.state == "ready"


def test_all_breakpoints_is_empty_without_breakpoints_or_paths(window, tmp_path):
    assert window.debugging.all_breakpoints() == {}
    untitled = window.editing.new_file("Python")
    untitled.toggle_breakpoint(1)  # not saved: no path to send
    _open(window, tmp_path, "a = 1\n")  # saved, but no breakpoint
    assert window.debugging.all_breakpoints() == {}


# --- DebugController: paths --------------------------------------------------------------


def test_all_breakpoints_are_keyed_by_real_path(window, tmp_path):
    real = tmp_path / "vrai"
    real.mkdir()
    link = tmp_path / "lien"
    link.symlink_to(real, target_is_directory=True)
    editor = _open(window, link, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(2)
    assert window.debugging.all_breakpoints() == {os.path.realpath(real / "prog.py"): {2}}


def test_debug_a_file_in_a_long_folder(live_window, qtbot, tmp_path):
    folder = tmp_path
    for i in range(4):
        folder = folder / f"Dossier d'élève très long numéro {i} avec espaces"
    folder.mkdir(parents=True)
    editor = _open(live_window, folder, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(2)
    event = _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert event["line"] == 2
    assert _finish(live_window, qtbot, live_window.debugging.debug_or_continue) is True


def test_run_to_cursor_stops_on_the_cursor_line(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "a = 1\nb = 2\nc = 3\nd = 4\n")
    editor.toggle_breakpoint(1)
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    editor.setCursorPosition(2, 0)  # 0-based: line 3
    assert _pause(live_window, qtbot, live_window.debugging.run_to_cursor)["line"] == 3


# --- DebugController: concurrent calls ---------------------------------------------------


def test_pressing_debug_three_times_quickly_starts_one_run(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(2)
    pauses = []
    live_window.running.client.paused.connect(pauses.append)

    def triple():
        for _ in range(3):
            live_window.debugging.debug_or_continue()

    _pause(live_window, qtbot, triple)
    assert [e["line"] for e in pauses] == [2]
    assert _finish(live_window, qtbot, live_window.debugging.debug_or_continue) is True
    assert [e["line"] for e in pauses] == [2]


def test_breakpoint_added_while_paused_is_hit_on_resume(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "a = 1\nb = 2\nc = 3\nd = 4\n")
    editor.toggle_breakpoint(1)
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    editor.toggle_breakpoint(4)  # sent to the runner straight away
    assert _pause(live_window, qtbot, live_window.debugging.debug_or_continue)["line"] == 4


def test_end_of_run_clears_the_arrow_stack_and_watch_values(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "k = 1\nk = 2\n")
    live_window.watches._edit.setText("k")
    live_window.watches._add_button.click()
    editor.toggle_breakpoint(2)
    arrow = 1 << _CURRENT_LINE_MARKER
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert live_window.callstack.topLevelItemCount() == 1
    assert live_window.watches._tree.topLevelItem(0).text(1) == "1"
    assert editor.markerFindNext(0, arrow) == 1  # 0-based index of line 2
    _finish(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert live_window.callstack.topLevelItemCount() == 0
    assert live_window.watches._tree.topLevelItem(0).text(1) == ""
    assert live_window.watches.expressions() == ["k"]
    assert editor.markerFindNext(0, arrow) == -1


def test_step_actions_follow_the_state(live_window, qtbot, tmp_path):
    commands = live_window.commands
    assert not commands["step_over"].isEnabled() and commands["debug"].isEnabled()
    editor = _open(live_window, tmp_path, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(1)
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert all(
        commands[a].isEnabled() for a in ("step_into", "step_over", "step_out", "run_to_cursor")
    )
    assert commands["run_selection"].isEnabled() and not commands["run"].isEnabled()
    assert commands["stop"].isEnabled()
    assert live_window.status_engine.property("state") == "paused"
    _finish(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert not commands["step_over"].isEnabled()


# --- ExtrasController --------------------------------------------------------------------


def test_tool_dialogs_are_created_once_and_reused(window):
    window.extras.open_install_module()
    window.extras.open_install_module()
    first = window.extras._dialogs["install_module"]
    window.extras.open_jupyter()
    window.extras.open_jupyter()
    assert window.extras._dialogs["install_module"] is first
    assert set(window.extras._dialogs) == {"install_module", "jupyter"}
    window.extras.shutdown()


@pytest.mark.parametrize("name", [None, "", "fonction_inconnue"])
def test_lycee_help_with_no_or_unknown_name_still_opens(window, name):
    dialog = window.extras.open_lycee_help(name)
    assert dialog.isVisible()
    assert window.extras.open_lycee_help(name) is dialog
    dialog.close()


def test_preferences_at_the_bounds_are_applied(window, settings):
    window.extras.apply_preferences(Preferences(font_size=MAX_FONT_SIZE, theme="clair", author=""))
    assert settings.font_size() == MAX_FONT_SIZE
    window.extras.apply_preferences(Preferences(font_size=MIN_FONT_SIZE))
    assert settings.font_size() == MIN_FONT_SIZE and settings.theme() == "automatique"


def test_preferences_accepted_with_styles_apply(window, settings):
    with mock.patch(
        "edupymac.extras.PreferencesDialog.exec", return_value=QDialog.DialogCode.Accepted
    ):
        assert window.extras.open_preferences(theme=True) is True


def test_theme_change_reaches_every_open_editor(window, settings):
    editors = [window.editing.new_file("Python") for _ in range(3)]
    calls = []
    for e in editors:
        e.set_theme = lambda theme, e=e: calls.append((e, theme))
    settings.set_theme("clair")
    assert sorted(id(e) for e, _ in calls) == sorted(id(e) for e in editors)


def test_examples_menu_rebuilt_twice_has_no_duplicates(window):
    before = [a.text() for a in window.menus["examples"].actions()]
    window.extras.build_examples_menu()
    window.extras.build_examples_menu()
    assert [a.text() for a in window.menus["examples"].actions()] == before


def test_examples_menu_with_no_examples_is_empty(window):
    with mock.patch("edupymac.extras.list_examples", return_value=[]):
        window.extras.build_examples_menu()
    assert window.menus["examples"].actions() == []


def test_opening_an_empty_example(window, tmp_path):
    path = tmp_path / "01_vide.py"
    path.write_text("", encoding="utf-8")
    editor = window.extras.open_example(Example("Vide", "Bases", path))
    assert editor.text() == "" and not editor.isModified()


def test_extras_shutdown_twice_is_harmless(window):
    window.extras.open_jupyter()
    window.extras.shutdown()
    window.extras.shutdown()


# --- Settings ----------------------------------------------------------------------------


def test_corrupt_theme_in_the_settings_file_falls_back_to_automatique(tmp_path):
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    store.setValue("editor/theme", "violet")
    assert Settings(store).theme() == "automatique"


def test_setting_the_same_theme_emits_nothing(settings, qtbot):
    changes = []
    settings.theme_changed.connect(changes.append)
    settings.set_theme("automatique")  # the default already
    settings.set_theme("clair")
    settings.set_theme("clair")
    assert changes == ["clair"]


@pytest.mark.parametrize("author, stored", [("", ""), ("   ", ""), ("  Zoé  ", "Zoé")])
def test_author_spaces(settings, author, stored):
    settings.set_author(author)
    assert settings.author() == stored


def test_very_long_author_round_trips(settings):
    name = "Élève " * 1000
    settings.set_author(name)
    assert settings.author() == name.strip()


# --- RunController additions -------------------------------------------------------------


def test_save_for_run_with_no_editor_is_none(live_window):
    assert live_window.running.save_for_run(None) is None


def test_console_line_while_paused_runs_in_the_paused_program(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "k = 41\nk = 0\n")
    editor.toggle_breakpoint(2)
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    event = _pause(live_window, qtbot, lambda: live_window.console.submitted.emit("print(k + 1)"))
    assert event["line"] == 2
    live_window.running.flush_output()
    assert "42" in live_window.console.toPlainText()


def test_run_is_refused_while_paused_with_a_french_message(live_window, qtbot, tmp_path):
    editor = _open(live_window, tmp_path, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(1)
    _pause(live_window, qtbot, live_window.debugging.debug_or_continue)
    assert live_window.running.run_current_file() is False
    assert "débogage est en pause" in live_window.statusBar().currentMessage()
