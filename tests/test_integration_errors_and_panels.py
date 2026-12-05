"""Errors go to Messages and the error line; Points d'arrêts and find in files are wired."""

import os

from PyQt6.QtWidgets import QDialog

from edupymac.tools import FindInFilesDialog

WAIT_MS = 15_000


def _open(window, folder, text, name="prog.py"):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return window.editing.open_path(str(path))


def test_an_error_is_listed_in_messages_and_the_cursor_goes_to_its_line(
    live_window, qtbot, tmp_path
):
    w = live_window
    editor = _open(w, tmp_path, "a = 1\n\nb = a / 0\n")
    with qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.running.run_current_file()
    row = w.messages.topLevelItem(0)
    assert row.text(0) == "ZeroDivisionError: division by zero"
    assert (row.text(1), row.text(2)) == ("prog.py", "3")
    assert editor.getCursorPosition()[0] == 2
    with qtbot.waitSignal(w.messages.location_activated) as blocker:
        w.messages.itemDoubleClicked.emit(row, 0)
    assert blocker.args == [os.path.realpath(tmp_path / "prog.py"), 3]


def test_messages_are_cleared_by_the_next_run(live_window, qtbot, tmp_path):
    w = live_window
    editor = _open(w, tmp_path, "1 / 0\n")
    with qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.running.run_current_file()
    editor.setText("print('ok')\n")
    with qtbot.waitSignal(w.running.client.finished, timeout=WAIT_MS):
        w.running.run_current_file()
    assert w.messages.topLevelItemCount() == 0


def test_breakpoints_show_in_their_panel(window, tmp_path):
    editor = _open(window, tmp_path, "a = 1\nb = 2\nc = 3\n")
    editor.toggle_breakpoint(3)
    editor.toggle_breakpoint(1)
    panel = window.breakpoints
    rows = [(panel.topLevelItem(i).text(0), panel.topLevelItem(i).text(1)) for i in range(2)]
    assert rows == [("prog.py", "1"), ("prog.py", "3")]
    editor.clear_breakpoints()
    assert panel.topLevelItemCount() == 0


def test_find_in_files_lists_matches_in_messages(window, tmp_path, monkeypatch):
    _open(window, tmp_path, "x = 1\nprint(x)\n")
    (tmp_path / "other.py").write_text("y = 2\nprint(y)\n", encoding="utf-8")
    monkeypatch.setattr(FindInFilesDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(FindInFilesDialog, "text", lambda self: "print")
    window.commands["find_in_files"].trigger()
    messages = window.messages
    found = {(messages.topLevelItem(i).text(1), messages.topLevelItem(i).text(2)) for i in range(2)}
    assert found == {("prog.py", "2"), ("other.py", "2")}
    assert messages.topLevelItem(0).text(0).startswith("print(")


def test_check_syntax_lists_the_error_and_goes_to_its_line(window, tmp_path):
    editor = _open(window, tmp_path, "a = 1\nif a\n    pass\n")
    assert window.editing.check_syntax() is False
    row = window.messages.topLevelItem(0)
    assert row.text(0).startswith("SyntaxError:")
    assert row.text(2) == "2"
    assert editor.getCursorPosition()[0] == 1


def test_check_syntax_on_correct_code(window, tmp_path):
    _open(window, tmp_path, "a = 1\n")
    window.commands["check_syntax"].trigger()
    assert window.messages.topLevelItemCount() == 0
    assert window.statusBar().currentMessage() == "Syntaxe correcte"


def test_add_watch_watches_the_word_under_the_cursor(window, tmp_path):
    editor = _open(window, tmp_path, "total = 1\n")
    editor.setCursorPosition(0, 2)
    window.commands["add_watch"].trigger()
    window.commands["add_watch"].trigger()  # already watched: not added twice
    assert window.watches.expressions() == ["total"]


def test_next_and_previous_editor_wrap_around(window, tmp_path):
    first = _open(window, tmp_path, "a = 1\n", "a.py")
    second = _open(window, tmp_path, "b = 1\n", "b.py")
    tabs = window.editor_tabs
    window.commands["next_editor"].trigger()
    assert tabs.current_editor() is first
    window.commands["previous_editor"].trigger()
    assert tabs.current_editor() is second
