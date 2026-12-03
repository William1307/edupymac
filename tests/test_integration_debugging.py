"""Debugging through MainWindow with a real Python process."""

from edupymac.debugview import CallStackPanel, WatchesPanel

PROGRAM = """def double(k):
    r = 2 * k
    return r

total = 0
for i in range(3):
    total = total + double(i)
print("total", total)
"""


def _open(window, tmp_path, text=PROGRAM, name="prog.py"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return window.editing.open_path(str(path))


def _console(window):
    window.running.flush_output()
    return window.console.toPlainText()


def _pause(window, qtbot, trigger):
    with qtbot.waitSignal(window.running.client.paused, timeout=15000) as blocker:
        trigger()
    return blocker.args[0]


def test_debug_panels_are_docked(window):
    assert isinstance(window.docks["callstack"].widget(), CallStackPanel)
    assert isinstance(window.docks["watches"].widget(), WatchesPanel)
    assert not window.commands["step_into"].isEnabled()


def test_breakpoint_pauses_with_current_line_stack_and_locals(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path)
    editor.toggle_breakpoint(2)
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    assert event["line"] == 2
    assert w.running.client.state == "paused"
    assert w.commands["step_over"].isEnabled() and w.commands["stop"].isEnabled()
    assert w.callstack.topLevelItemCount() == 2  # <module> and double
    names = {
        w.variables.topLevelItem(0).child(i).text(0)
        for i in range(w.variables.topLevelItem(0).childCount())
    }
    assert "k" in names
    assert w.status_engine.property("state") == "paused"


def test_step_and_continue_to_the_end(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path)
    editor.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    event = _pause(w, qtbot, w.commands["step_over"].trigger)
    assert event["line"] == 3
    editor.clear_breakpoints()  # sent to the runner while paused
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.commands["debug"].trigger()  # F9 again continues
    assert "total 6" in _console(w)
    assert w.callstack.topLevelItemCount() == 0
    qtbot.waitUntil(lambda: w.running.client.state == "ready", timeout=5000)


def test_watches_are_evaluated_on_pause(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path)
    editor.toggle_breakpoint(2)
    w.watches.expressions_changed.emit(["2*k", "absent"])
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    values = {v["expr"]: v["repr"] for v in event["watches"]}
    assert values["2*k"] == "0"
    assert "NameError" in values["absent"]


def test_console_works_while_paused(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path)
    editor.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    _pause(w, qtbot, lambda: w.console.submitted.emit("print('k vaut', k)"))
    assert "k vaut 0" in _console(w)


def test_stop_while_paused_ends_the_run(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path)
    editor.toggle_breakpoint(2)
    _pause(w, qtbot, w.commands["debug"].trigger)
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.commands["stop"].trigger()
    qtbot.waitUntil(lambda: w.running.client.state == "ready", timeout=5000)
    assert "Traceback" not in _console(w)


def test_uncaught_error_pauses_on_its_line(live_window, qtbot, tmp_path):
    w = live_window
    _open(w, tmp_path, "x = 1\ny = x / 0\n", "erreur.py")
    event = _pause(w, qtbot, w.commands["debug"].trigger)
    assert event["line"] == 2
    assert event["exception"]["type"] == "ZeroDivisionError"
    assert "ZeroDivisionError" in w.statusBar().currentMessage()
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.commands["step_over"].trigger()
    assert "ZeroDivisionError" in _console(w)
