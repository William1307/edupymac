"""Exécuter and Déboguer run the editor's text as it is: nothing is saved, nothing is asked."""

from unittest import mock

from edupymac.editor.widget import _CURRENT_LINE_MARKER

WAIT_MS = 15_000


def _console(window):
    window.running.flush_output()
    return window.console.toPlainText()


def _no_save(window):
    return mock.patch.object(window.editor_tabs, "save", side_effect=AssertionError("saved"))


def test_untitled_document_runs_without_a_save_dialog(live_window, qtbot):
    w = live_window
    editor = w.editor_tabs.new_document("print('sans nom', __name__)\n")
    with _no_save(w), qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        assert w.running.run_current_file() is True
    assert "sans nom __main__" in _console(w)
    assert w.editor_tabs.path_of(editor) is None


def test_modified_file_runs_its_text_and_stays_unsaved(live_window, qtbot, tmp_path):
    w = live_window
    path = tmp_path / "prog.py"
    path.write_text("print('ancien')\n", encoding="utf-8")
    editor = w.editing.open_path(str(path))
    editor.setText("print('nouveau')\n")
    with _no_save(w), qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.running.run_current_file()
    assert "nouveau" in _console(w)
    assert path.read_text(encoding="utf-8") == "print('ancien')\n"
    assert editor.isModified()


def test_traceback_of_an_untitled_document_leads_back_to_its_tab(live_window, qtbot):
    w = live_window
    editor = w.editor_tabs.new_document("a = 1\nboum\n")
    title = w.editor_tabs.title_of(editor)
    with qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.running.run_current_file()
    assert f'File "<{title}>", line 2' in _console(w)
    w.editor_tabs.new_document("autre\n")  # another tab is current now
    w.running.open_location(f"<{title}>", 2)
    assert w.editor_tabs.current_editor() is editor
    assert editor.getCursorPosition() == (1, 0)


def test_unknown_angle_bracket_location_is_ignored(live_window):
    w = live_window
    editor = w.editor_tabs.new_document("a = 1\n")
    w.running.open_location("<console>", 1)
    assert w.editor_tabs.current_editor() is editor


def test_untitled_document_is_debugged_without_saving(live_window, qtbot):
    w = live_window
    editor = w.editor_tabs.new_document("a = 1\nb = 2\n")
    editor.toggle_breakpoint(2)
    with _no_save(w), qtbot.waitSignal(w.running.client.paused, timeout=WAIT_MS) as blocker:
        assert w.debugging.debug_or_continue() is True
    assert blocker.args[0]["line"] == 2
    assert editor.markerFindNext(0, 1 << _CURRENT_LINE_MARKER) == 1  # its arrow, on line 2
    with qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.debugging.debug_or_continue()
