"""Run, console, input(), Stop and Restart through MainWindow with a real Python process."""

from unittest import mock

from edupymac.running import RESTART_MESSAGE


def _console_text(window):
    window.running.flush_output()
    return window.console.toPlainText()


def _wait_ready(window, qtbot):
    qtbot.waitUntil(lambda: window.running.client.state == "ready", timeout=15000)


def test_engine_starts_and_shows_a_prompt(live_window):
    assert live_window.commands["run"].isEnabled()
    assert not live_window.commands["stop"].isEnabled()
    assert _console_text(live_window).rstrip().endswith(">>>")


def test_run_file_prints_and_fills_variables(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "prog.py"
    path.write_text("x = 6 * 7\nprint('résultat', x)\n", encoding="utf-8")
    w.editing.open_path(str(path))
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        assert w.running.run_current_file()
    text = _console_text(w)
    assert RESTART_MESSAGE in text
    assert "résultat 42" in text
    assert w.variables.topLevelItemCount() >= 1


def test_run_saves_a_modified_file_first(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "prog.py"
    path.write_text("print('ancien')\n", encoding="utf-8")
    editor = w.editing.open_path(str(path))
    editor.setText("print('nouveau')\n")
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.running.run_current_file()
    assert path.read_text(encoding="utf-8") == "print('nouveau')\n"
    assert "nouveau" in _console_text(w)


def test_exception_is_shown_in_the_console(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "boom.py"
    path.write_text("1 / 0\n", encoding="utf-8")
    w.editing.open_path(str(path))
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.running.run_current_file()
    assert "ZeroDivisionError" in _console_text(w)


def test_console_line_runs_in_the_interpreter(live_window, qtbot):
    w = live_window
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.console.submitted.emit("print(2 ** 10)")
    assert "1024" in _console_text(w)


def test_run_selection_uses_the_console_namespace(live_window, qtbot):
    w = live_window
    editor = w.editing.new_file("Python")
    editor.setText("y = 5\nprint(y * 3)\n")
    editor.selectAll()
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        assert w.running.run_selection()
    assert "15" in _console_text(w)


def test_input_goes_through_the_python_input_dialog(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "ask.py"
    path.write_text("n = input('Ton nom ? ')\nprint('Bonjour', n)\n", encoding="utf-8")
    w.editing.open_path(str(path))
    with (
        mock.patch("edupymac.running.QInputDialog.getText", return_value=("Ada", True)) as dialog,
        qtbot.waitSignal(w.running.client.finished, timeout=15000),
    ):
        w.running.run_current_file()
    assert dialog.call_args.args[1] == "Python input"
    assert "Bonjour Ada" in _console_text(w)


def test_stop_interrupts_an_infinite_loop(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "loop.py"
    path.write_text("print('dans la boucle')\nwhile True:\n    pass\n", encoding="utf-8")
    w.editing.open_path(str(path))
    w.running.run_current_file()
    # Wait until the loop runs, so SIGINT lands in user code (not the 2 s kill fallback).
    qtbot.waitUntil(lambda: "dans la boucle" in _console_text(w), timeout=15000)
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.commands["stop"].trigger()
    _wait_ready(w, qtbot)
    assert "KeyboardInterrupt" in _console_text(w)


def test_restart_clears_the_namespace(live_window, qtbot):
    w = live_window
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.console.submitted.emit("z = 1")
    w.commands["restart"].trigger()
    _wait_ready(w, qtbot)
    with qtbot.waitSignal(w.running.client.finished, timeout=15000):
        w.console.submitted.emit("print('z' in globals())")
    assert _console_text(w).rstrip().splitlines()[-2] == "False"


def test_flooding_print_is_batched(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "flood.py"
    path.write_text("for i in range(20000):\n    print(i)\n", encoding="utf-8")
    w.editing.open_path(str(path))
    with mock.patch.object(w.console, "append_output", wraps=w.console.append_output) as out:
        with qtbot.waitSignal(w.running.client.finished, timeout=30000):
            w.running.run_current_file()
        w.running.flush_output()
    assert "19999" in w.console.toPlainText()
    assert out.call_count < 2000
