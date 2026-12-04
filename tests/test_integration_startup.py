"""Start-up as in EduPython: an empty module1, and the interpreter's banner in the console."""

import sys


def test_startup_opens_an_untouched_module1(window):
    window.open_startup_module()
    tabs = window.editor_tabs
    editor = tabs.current_editor()
    assert tabs.tabText(tabs.currentIndex()) == "module1"
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert editor.text().splitlines()[0].endswith(f"en Python {version}")
    assert editor.getCursorPosition() == (2, 0)  # EduPython's 3:1
    assert not editor.isModified()


def test_new_module_needs_no_template_choice(window):
    window.commands["new_module"].trigger()
    assert window.editor_tabs.count() == 1


def test_banner_is_shown_once_when_the_interpreter_first_starts(window):
    client = window.running.client
    client.python_version = "3.13.1 (main, Jan 1 2026)\n[Clang 17]"
    client.python_platform = "darwin"
    window.running._on_state_changed("ready")
    text = window.console.toPlainText()
    assert "*** Python 3.13.1 (main, Jan 1 2026) [Clang 17] on darwin. ***" in text
    assert "*** Distant Python engine is active ***" in text
    assert text.rstrip().endswith(">>>")  # the prompt comes after the banner
    window.running._on_state_changed("error")
    window.running._on_state_changed("ready")  # a restart does not greet again
    assert window.console.toPlainText().count("Distant Python engine") == 1


def test_the_real_interpreter_reports_its_version(live_window, qtbot):
    qtbot.waitUntil(lambda: "*** Python 3." in live_window.console.toPlainText(), timeout=5000)
