"""jedi completion attached to the editors and the console of MainWindow."""

from PyQt6.QtCore import Qt


def test_editors_get_tab_completion(window, qtbot):
    window.show()
    editor = window.editing.new_file("Python")
    editor.setText("import random\nrandom.randi")
    editor.setCursorPosition(1, len("random.randi"))
    editor.setFocus()
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: "random.randint" in editor.text(), timeout=10000)


def test_startup_module_pops_up_completions_while_typing(window, qtbot):
    window.show()
    window.open_startup_module()
    editor = window.editor_tabs.current_editor()
    editor.setFocus()
    qtbot.keyClicks(editor, "prin")
    popup = window.editor_completer.popup
    qtbot.waitUntil(popup.isVisible, timeout=10000)
    assert popup.current_completion().name == "print"


def test_tab_still_indents_on_an_empty_line(window, qtbot):
    window.show()
    editor = window.editing.new_file("Python")
    editor.setText("")
    editor.setFocus()
    qtbot.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.text().startswith("    ")


def test_console_tab_completes_runtime_names(window, qtbot):
    window.show()
    window.running.client.variables_changed.emit(
        [{"name": "ma_liste", "type": "list", "repr": "[1, 2]"}]
    )
    console = window.console
    console.show_prompt()
    console.setFocus()
    console.textCursor().insertText("ma_l")
    qtbot.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: console.toPlainText().rstrip().endswith(">>> ma_liste"), timeout=10000)
