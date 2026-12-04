"""Debugger wiring that mutation testing found unpinned (see the round-2 hardening PR)."""

import os
import signal

import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QComboBox, QDialog, QListWidget

from edupymac.console import PROMPT
from edupymac.debugging import STEP_ACTIONS
from edupymac.editor.widget import _CURRENT_LINE_MARKER
from edupymac.learning import LYCEE_FUNCTIONS
from edupymac.main_window import NOT_YET
from edupymac.preferences import Preferences, PreferencesDialog
from edupymac.running import RESTART_MESSAGE
from edupymac.tools import InstallModuleDialog, JupyterDialog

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
    with qtbot.waitSignal(window.running.client.finished, timeout=WAIT_MS):
        trigger()


def has_arrow(editor, line):
    return bool(editor.markersAtLine(line - 1) & (1 << _CURRENT_LINE_MARKER))


def on_top(dock):
    """A tabbed dock stays ``isVisible()`` behind another tab: look at what is painted."""
    return not dock.visibleRegion().isEmpty()


def variable_names(window):
    root = window.variables.topLevelItem(0)
    return {root.child(i).text(0) for i in range(root.childCount())} if root else set()


def test_debug_actions_are_not_marked_coming_soon(window):
    for action_id in ("debug", *STEP_ACTIONS):
        assert NOT_YET.lower() not in window.commands[action_id].toolTip()


def test_debug_announces_a_fresh_namespace_and_brings_the_console_up(live_window, qtbot, tmp_path):
    w = live_window
    w.show()
    _open(w, tmp_path, "x = 1\n")
    w.docks["variables"].raise_()
    assert not on_top(w.docks["console"])  # tabbed behind Variables
    _finish(w, qtbot, lambda: setattr(w, "_ok", w.debugging.debug_or_continue()))
    assert w._ok is True
    assert RESTART_MESSAGE in w.console.toPlainText()
    assert on_top(w.docks["console"])


def test_continue_reports_true(live_window, qtbot, tmp_path):
    w = live_window
    _open(w, tmp_path, "a = 1\nb = 2\n").toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    _finish(w, qtbot, lambda: setattr(w, "_ok", w.debugging.debug_or_continue()))
    assert w._ok is True


def test_pause_at_module_level(live_window, qtbot, tmp_path):
    w = live_window
    w.show()
    _open(w, tmp_path, 'x = 41\nprint("avant")\ny = x + 1\n').toggle_breakpoint(3)
    w.docks["callstack"].hide()
    _pause(w, qtbot, w.commands["debug"].trigger)
    assert "avant" in w.console.toPlainText()  # flushed before the pause is shown
    assert w.statusBar().currentMessage() == "Pause ligne 3"
    assert "x" in variable_names(w)  # module level: the globals
    assert w.console.document().lastBlock().text() == PROMPT
    assert w.docks["callstack"].isVisible()  # shown on the first pause
    assert on_top(w.docks["variables"])


def test_call_stack_dock_is_shown_only_on_the_first_pause(live_window, qtbot, tmp_path):
    w = live_window
    w.show()
    _open(w, tmp_path, "a = 1\nb = 2\nc = 3\n").toggle_breakpoint(1)
    _pause(w, qtbot, w.commands["debug"].trigger)
    w.docks["callstack"].hide()  # the student closes it
    _pause(w, qtbot, w.commands["step_over"].trigger)
    assert not w.docks["callstack"].isVisible()


def test_pause_on_an_exception_says_so(live_window, qtbot, tmp_path):
    w = live_window
    _open(w, tmp_path, "x = 1\n1 / 0\n")
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    assert event["line"] == 2
    message = w.statusBar().currentMessage()
    assert message == "Arrêt sur erreur : ZeroDivisionError: division by zero"


def test_pause_in_another_file_moves_the_arrow_there(live_window, qtbot, tmp_path):
    w = live_window
    lib = _open(w, tmp_path, "def f():\n    return 1\n", name="outil.py")
    main = _open(w, tmp_path, "import outil\nr = outil.f()\nprint(r)\n")
    main.toggle_breakpoint(2)
    lib.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    assert has_arrow(main, 2)
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    assert event["file"].endswith("outil.py")
    assert has_arrow(lib, 2) and not has_arrow(main, 2)


def test_a_forced_restart_clears_the_arrow_and_the_stack(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path, "a = 1\nb = 2\n")
    editor.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    w.running.client.restarted.emit()  # the runner ignored Stop and was killed
    assert not has_arrow(editor, 2)
    assert w.callstack.topLevelItemCount() == 0


def test_activating_a_frame_opens_its_line(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path, "def f():\n    return 1\n\nf()\n")
    editor.toggle_breakpoint(2)
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    path = event["file"]
    w.callstack.frame_activated.emit(path, 4)  # the <module> frame, on the call
    assert w.editor_tabs.current_editor().getCursorPosition() == (3, 0)


LOOP = 'print("dans la boucle")\nwhile True:\n    pass\n'


def start_loop(window, qtbot, path):
    """Run LOOP until it is inside its loop: a Stop sent earlier may hit the runner itself."""
    with qtbot.waitSignal(
        window.running.client.output, timeout=WAIT_MS, check_params_cb=lambda t, _s: "boucle" in t
    ):
        window.running.client.run_file(path)


def spy_breakpoints(monkeypatch, window):
    calls = []
    monkeypatch.setattr(
        window.running.client, "set_breakpoints", lambda path, lines: calls.append((path, lines))
    )
    return calls


def test_breakpoints_are_sent_once_even_after_switching_tabs(live_window, tmp_path, monkeypatch):
    w = live_window
    first = _open(w, tmp_path, "a = 1\n", name="un.py")
    second = _open(w, tmp_path, "b = 2\n", name="deux.py")
    for editor in (first, second, first, second):
        w.editor_tabs.setCurrentWidget(editor)
    calls = spy_breakpoints(monkeypatch, w)
    first.toggle_breakpoint(1)
    assert calls == [(os.path.realpath(tmp_path / "un.py"), {1})]


def test_breakpoints_of_an_untitled_document_are_kept_local(live_window, monkeypatch):
    w = live_window
    editor = w.editor_tabs.new_document("a = 1\n")  # "new" would ask for a template
    calls = spy_breakpoints(monkeypatch, w)
    editor.toggle_breakpoint(1)
    assert calls == []


def test_breakpoints_reach_a_running_program(live_window, qtbot, tmp_path, monkeypatch):
    w = live_window
    editor = _open(w, tmp_path, LOOP)
    path = os.path.realpath(tmp_path / "prog.py")
    start_loop(w, qtbot, path)
    calls = spy_breakpoints(monkeypatch, w)
    editor.toggle_breakpoint(2)
    assert calls == [(path, {2})]
    _finish(w, qtbot, w.running.client.stop)


# --- ExtrasController ---------------------------------------------------------------------


def output_text(window):
    return window.output_panel.toPlainText()


def test_extras_use_the_given_python(window):
    from edupymac.extras import ExtrasController

    assert ExtrasController(window, "/chemin/vers/python").python == "/chemin/vers/python"


def test_jupyter_log_goes_to_the_output_panel(window):
    window.extras.jupyter.output.emit("journal jupyter\n")
    assert "journal jupyter" in output_text(window)


@pytest.mark.parametrize(
    ("action_id", "dialog_class"),
    [("jupyter", JupyterDialog), ("install_module", InstallModuleDialog)],
)
def test_tool_dialog_is_shown_reused_and_relays_output(window, action_id, dialog_class):
    window.commands[action_id].trigger()
    window.commands[action_id].trigger()
    dialogs = window.findChildren(dialog_class)
    assert len(dialogs) == 1 and dialogs[0].isVisible()
    dialogs[0].output.emit("sortie de l'outil\n")
    assert "sortie de l'outil" in output_text(window)


def fake_preferences_exec(monkeypatch, accept, seen):
    def exec_(dialog):
        seen.append(dialog.focusWidget() is dialog.findChild(QComboBox))
        if accept:
            monkeypatch.setattr(
                dialog,
                "preferences",
                lambda: Preferences(font_size=17, theme="clair", author="Ada"),
            )
        return QDialog.DialogCode.Accepted if accept else QDialog.DialogCode.Rejected

    monkeypatch.setattr(PreferencesDialog, "exec", exec_)


@pytest.mark.parametrize(("action_id", "theme_focused"), [("styles", True), ("preferences", False)])
def test_styles_opens_options_on_the_theme(window, monkeypatch, action_id, theme_focused):
    seen = []
    fake_preferences_exec(monkeypatch, False, seen)
    window.commands[action_id].trigger()
    assert seen == [theme_focused]


def test_accepted_options_are_saved(window, settings, monkeypatch):
    fake_preferences_exec(monkeypatch, True, [])
    assert window.extras.open_preferences() is True
    assert (settings.font_size(), settings.theme(), settings.author()) == (17, "clair", "Ada")


def test_lycee_help_opens_on_the_asked_function(window):
    name = LYCEE_FUNCTIONS[-1].name
    dialog = window.extras.open_lycee_help(name)
    assert dialog.isVisible()
    assert dialog.findChild(QListWidget).currentItem().text() == name


def test_shutdown_stops_jupyter_and_closes_the_tool_dialogs(window, monkeypatch):
    stopped = []
    monkeypatch.setattr(window.extras.jupyter, "stop", lambda: stopped.append(1))
    window.commands["install_module"].trigger()
    window.extras.shutdown()
    assert stopped == [1]
    assert not window.findChild(InstallModuleDialog).isVisible()


# --- RunController ------------------------------------------------------------------------


def restart_messages(window):
    window.running.flush_output()
    return window.console.toPlainText().count(RESTART_MESSAGE)


def test_clicking_a_traceback_location_opens_the_line(live_window, tmp_path):
    w = live_window
    path = tmp_path / "prog.py"
    path.write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
    w.console.location_activated.emit(str(path), 3)
    assert w.editor_tabs.path_of(w.editor_tabs.current_editor()) is not None
    assert w.editor_tabs.current_editor().getCursorPosition() == (2, 0)


def test_restart_announces_the_fresh_namespace(live_window, qtbot):
    w = live_window
    before = restart_messages(w)
    w.commands["restart"].trigger()
    qtbot.waitUntil(lambda: w.running.client.state == "ready", timeout=WAIT_MS)
    assert restart_messages(w) == before + 1


def test_a_killed_runner_announces_the_fresh_namespace(live_window):
    w = live_window
    before = restart_messages(w)
    w.running.client.restarted.emit()  # Stop was ignored and the runner was killed
    assert restart_messages(w) == before + 1


def spy_save(monkeypatch, window, result):
    saved = []

    def save(editor):
        saved.append(editor)
        return result

    monkeypatch.setattr(window.editor_tabs, "save", save)
    return saved


def test_an_untitled_unmodified_document_is_saved_before_running(live_window, monkeypatch):
    w = live_window
    editor = w.editor_tabs.new_document("print(1)\n")
    editor.setModified(False)
    saved = spy_save(monkeypatch, w, False)
    assert w.running.save_for_run(editor) is None
    assert saved == [editor]


def test_a_failed_save_runs_nothing(live_window, tmp_path, monkeypatch):
    w = live_window
    editor = _open(w, tmp_path, "a = 1\n")
    editor.setText("a = 2\n")  # modified: it must be saved before running
    spy_save(monkeypatch, w, False)
    assert w.running.save_for_run(editor) is None


def test_run_selection_while_paused_runs_in_the_paused_program(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path, "a = 41\nb = 2\n")
    editor.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    assert w.commands["run_selection"].isEnabled()
    editor.setText("print(a + 1)\n")
    editor.setCursorPosition(0, 0)
    with qtbot.waitSignal(w.running.client.paused, timeout=WAIT_MS):  # refreshed, still paused
        assert w.running.run_selection() is True
    w.running.flush_output()
    assert "42" in w.console.toPlainText()


def test_run_selection_while_a_program_runs_is_refused(live_window, qtbot, tmp_path):
    w = live_window
    _open(w, tmp_path, LOOP)
    start_loop(w, qtbot, os.path.realpath(tmp_path / "prog.py"))
    assert not w.commands["run_selection"].isEnabled()
    assert w.running.run_selection() is False
    assert w.statusBar().currentMessage() == "Un programme est déjà en cours d'exécution."
    _finish(w, qtbot, w.running.client.stop)


def test_running_while_paused_says_how_to_go_on(live_window, qtbot, tmp_path):
    w = live_window
    _open(w, tmp_path, "a = 1\nb = 2\n").toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    assert w.running.run_current_file() is False
    message = w.statusBar().currentMessage()
    assert message == "Le débogage est en pause : continuez (F9) ou arrêtez-le (⌃F2)."


def type_in_console(window, text):
    window.console.setFocus()
    QTest.keyClicks(window.console, text)
    return window.console.document().lastBlock().text()


def test_console_accepts_typing_when_ready_and_paused(live_window, qtbot, tmp_path):
    w = live_window
    w.show()
    assert type_in_console(w, "abc") == PROMPT + "abc"
    _open(w, tmp_path, "a = 1\nb = 2\n").toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    assert type_in_console(w, "a") == PROMPT + "a"


def test_console_refuses_typing_after_the_runner_died(live_window, qtbot):
    w = live_window
    w.show()
    with qtbot.waitSignal(w.running.client.state_changed, timeout=WAIT_MS):
        os.kill(w.running.client._process.processId(), signal.SIGKILL)
    qtbot.waitUntil(lambda: w.running.client.state == "error", timeout=WAIT_MS)
    before = w.console.document().lastBlock().text()
    assert type_in_console(w, "x") == before


# --- EditingController and MainWindow -----------------------------------------------------


def looks(editor):
    lexer = editor.lexer()
    return lexer.paper(0).name(), lexer.font(0).pointSize()


def test_an_example_opens_clean_at_the_top_with_the_user_settings(window, settings, qtbot):
    from edupymac.editor import CodeEditor

    window.show()
    QApplication.setActiveWindow(window)
    window.console.setFocus()  # the focus starts elsewhere
    qtbot.waitUntil(window.console.hasFocus, timeout=WAIT_MS)
    settings.set_theme("clair")
    settings.set_font_size(19)
    editor = window.editing.open_text("a = 1\nb = 2\nc = 3\n", "exemple")
    reference = CodeEditor()
    reference.set_theme("clair")
    reference.set_font_size(19)
    assert looks(editor) == looks(reference)
    assert editor.isModified() is False
    assert editor.getCursorPosition() == (0, 0)
    qtbot.waitUntil(editor.hasFocus, timeout=WAIT_MS)


def test_an_opened_file_uses_the_user_theme(window, settings, tmp_path):
    from edupymac.editor import CodeEditor

    settings.set_theme("clair")
    editor = _open(window, tmp_path, "a = 1\n")
    reference = CodeEditor()
    reference.set_theme("clair")
    reference.set_font_size(settings.font_size())
    assert looks(editor) == looks(reference)


@pytest.mark.parametrize(
    ("state", "label"),
    [
        ("inactive", "inactif"),
        ("ready", "prêt"),
        ("busy", "en cours"),
        ("paused", "en pause (débogage)"),
        ("error", "erreur"),
    ],
)
def test_engine_light_tooltip_names_the_state(window, state, label):
    window.set_engine_state(state)
    assert window.status_engine.toolTip() == f"Interpréteur Python : {label}"


def test_closing_the_window_shuts_the_tools_down(window, monkeypatch):
    calls = []
    monkeypatch.setattr(window.extras, "shutdown", lambda: calls.append(1))
    window.close()
    assert calls == [1]


def test_run_is_offered_once_the_interpreter_is_ready(live_window):
    assert live_window.commands["run"].isEnabled()
