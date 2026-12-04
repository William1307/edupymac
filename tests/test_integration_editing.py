"""The editor, panels, menus and status bar working together inside MainWindow."""

from PyQt6.Qsci import QsciLexerPython

from edupymac.editor import CodeEditor


def test_welcome_page_until_a_document_is_open(window):
    assert window.central.currentWidget() is window.welcome
    window.editing.new_file("Lycée")
    assert window.central.currentWidget() is window.editor_tabs
    window.commands["close"].trigger()
    assert window.central.currentWidget() is window.welcome


def test_new_file_from_template_puts_the_cursor_after_the_import(window):
    editor = window.editing.new_file("Lycée")
    assert isinstance(editor, CodeEditor)
    assert editor.text().startswith("# Créé par ")
    assert "from lycee import *" in editor.text()
    assert editor.getCursorPosition()[0] == 2
    assert window.commands["save"].isEnabled()


def test_open_file_updates_outline_title_and_recent(window, settings, tmp_path, qtbot):
    path = tmp_path / "carre.py"
    path.write_text("import math\n\ndef carre(x):\n    return x * x\n", encoding="utf-8")
    window.editing.open_path(str(path))
    assert window.windowTitle().startswith("carre.py")
    assert str(path) in settings.recent_files()
    recent = [a.text() for a in window.menus["recent"].actions()]
    assert str(path) in recent
    names = [
        window.outline.topLevelItem(i).text(0) for i in range(window.outline.topLevelItemCount())
    ]
    assert names  # the outline was filled from the file


def test_status_bar_follows_cursor_and_modified_flag(window, qtbot):
    window.show()  # QScintilla only reports cursor moves for a painted widget
    editor = window.editing.new_file("Python")
    editor.setText("a = 1\nb = 2\n")
    editor.setCursorPosition(1, 3)
    # QScintilla reports cursor moves from its UI-update notification, via the event loop.
    qtbot.waitUntil(lambda: window.status_position.text() == "2: 4", timeout=2000)
    assert window.status_modified.text() == "Modifié"


def test_search_box_finds_text_in_the_editor(window):
    editor = window.editing.new_file("Python")
    editor.setText("x = 1\ntotal = x + 2\n")
    editor.setCursorPosition(0, 0)
    window.search_box.setText("total")
    assert window.editing.find(forward=True)
    assert editor.selectedText() == "total"
    window.search_box.setText("absent")
    assert not window.editing.find(forward=True)


def test_zoom_reaches_open_editors(window, settings):
    editor = window.editing.new_file("Python")
    before = settings.font_size()
    window.commands["zoom_in"].trigger()
    assert editor.lexer().font(QsciLexerPython.Default).pointSize() == before + 1
    assert window.console.font().pointSize() == before + 1


def test_file_explorer_opens_files(window, tmp_path):
    path = tmp_path / "prog.py"
    path.write_text("print(1)\n", encoding="utf-8")
    window.file_explorer.file_activated.emit(str(path))
    assert window.editing.current_path() == path


def test_print_writes_the_document_black_on_white(window, tmp_path):
    from PyQt6.Qsci import QsciPrinter, QsciScintilla
    from PyQt6.QtPrintSupport import QPrinter

    assert not window.commands["print"].isEnabled()  # nothing to print yet
    editor = window.editing.open_text("print('bonjour')\n" * 80)
    assert window.commands["print"].isEnabled()
    printer = QsciPrinter()
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "out.pdf"))
    window.editing.print_to(printer, editor)
    assert (tmp_path / "out.pdf").read_bytes().startswith(b"%PDF")
    mode = editor.SendScintilla(QsciScintilla.SCI_GETPRINTCOLOURMODE)
    assert mode == QsciScintilla.SC_PRINT_BLACKONWHITE
