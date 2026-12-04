"""Edge cases for completion: empty input, huge sources and docstrings, odd lines, concurrency."""

import pytest
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest

from edupymac.completion import CompletionEngine
from edupymac.completion.console import ConsoleCompleter
from edupymac.completion.editor import EditorCompleter
from edupymac.completion.engine import Completion, complete, completion_details, signature_help
from edupymac.completion.popup import CompletionPopup, doc_text, type_label
from edupymac.console import ConsoleWidget
from edupymac.editor import CodeEditor

WAIT_MS = 10_000


def names(items):
    return [c.name for c in items]


# --- complete() ---------------------------------------------------------------------------


def test_complete_on_empty_source_never_raises():
    assert isinstance(complete("", 1, 0), list)


def test_complete_extra_names_on_empty_source_offers_them_all():
    found = names(complete("", 1, 0, extra_names=[("zz_un", "int"), ("zz_deux", "str")]))
    assert {"zz_un", "zz_deux"} <= set(found)


def test_complete_extra_names_skips_duplicates_within_the_list():
    found = names(complete("zz", 1, 2, extra_names=[("zz_a", "int"), ("zz_a", "str")]))
    assert found.count("zz_a") == 1


@pytest.mark.parametrize("separator", ["\x0c", "\x1c", "\u2028", "\x85"])
def test_extra_names_use_jedi_lines_not_str_splitlines(separator):
    # jedi only splits on \n, \r\n and \r; str.splitlines also splits on these characters.
    source = f"x = '{separator}'\nab"
    found = names(complete(source, 2, 2, extra_names=[("abc", "int"), ("zzz", "int")]))
    assert "abc" in found
    assert "zzz" not in found


def test_extra_names_after_a_windows_line_ending():
    found = names(complete("x = 1\r\nab", 2, 2, extra_names=[("abc", "int"), ("zzz", "int")]))
    assert "abc" in found and "zzz" not in found


def test_complete_in_a_huge_source():
    source = "".join(f"variable_{i} = {i}\n" for i in range(5000)) + "variable_499"
    found = names(complete(source, 5001, len("variable_499")))
    assert "variable_4999" in found


def test_complete_in_a_very_long_line():
    source = "x = " + " + ".join(["1"] * 5000) + "\nimport random\nrandom.randi"
    assert names(complete(source, 3, len("random.randi"))) == ["randint"]


def test_complete_accented_identifiers():
    source = "élève = 1\nél"
    assert "élève" in names(complete(source, 2, 2))


# --- completion_details() and signature_help() ---------------------------------------------


def test_details_for_an_unknown_name_are_empty():
    assert completion_details("import random\nrandom.", 2, 7, "nope") == ("", "")


def test_details_on_empty_source_are_empty():
    assert completion_details("", 1, 0, "") == ("", "")


@pytest.mark.parametrize("line, column", [(0, 0), (99, 0), (1, 999)])
def test_details_with_positions_outside_the_source_never_raise(line, column):
    assert completion_details("import random\n", line, column, "random") == ("", "")


def test_signature_help_on_empty_source_is_none():
    assert signature_help("", 1, 0) is None


@pytest.mark.parametrize("line, column", [(0, 0), (99, 0), (1, 999)])
def test_signature_help_outside_the_source_is_none(line, column):
    assert signature_help("print(", line, column) is None


def test_signature_help_keeps_only_the_first_line_of_a_huge_docstring():
    body = "Première ligne.\n" + "suite très longue\n" * 20_000
    source = f'def f(x):\n    """{body}"""\nf('
    last = source.count("\n") + 1
    assert signature_help(source, last, 2) == "f(x)\nPremière ligne."


def test_signature_help_without_docstring_is_the_signature_alone():
    assert signature_help("def g(a, b=2):\n    pass\ng(", 3, 2) == "g(a, b=2)"


# --- CompletionEngine (worker thread) ------------------------------------------------------


@pytest.fixture
def engine():
    e = CompletionEngine()
    yield e
    e.shutdown()


def test_engine_answers_many_concurrent_requests_in_order(qtbot, engine):
    answered = []
    engine.completions_ready.connect(lambda i, _items: answered.append(i))
    for i in range(1, 51):
        engine.request(i, "import random\nrandom.ra", 2, 9)
    qtbot.waitUntil(lambda: len(answered) == 50, timeout=WAIT_MS * 3)
    assert answered == list(range(1, 51))


def test_engine_mixed_requests_each_get_their_own_answer(qtbot, engine):
    got = {}
    engine.completions_ready.connect(lambda i, items: got.setdefault(("c", i), names(items)))
    engine.signature_ready.connect(lambda i, text: got.setdefault(("s", i), text))
    engine.details_ready.connect(lambda i, sig, _doc: got.setdefault(("d", i), sig))
    engine.request(1, "import random\nrandom.randi", 2, 12)
    engine.request_signature(1, "print(", 1, 6)
    engine.request_details(1, "import random\nrandom.randi", 2, 12, "randint")
    qtbot.waitUntil(lambda: len(got) == 3, timeout=WAIT_MS)
    assert got[("c", 1)] == ["randint"]
    assert got[("s", 1)].startswith("print(")
    assert got[("d", 1)].startswith("randint(")


def test_engine_empty_source_request_is_answered(qtbot, engine):
    with qtbot.waitSignal(engine.completions_ready, timeout=WAIT_MS) as blocker:
        engine.request(7, "", 1, 0)
    assert blocker.args[0] == 7


def test_engine_shutdown_twice_is_harmless():
    e = CompletionEngine()
    e.shutdown()
    e.shutdown()


# --- popup -------------------------------------------------------------------------------


def make(*specs):
    return [Completion(name=n, complete=n, type=t) for n, t in specs]


@pytest.fixture
def popup(qtbot):
    p = CompletionPopup()
    qtbot.addWidget(p)
    return p


def key(k):
    return QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier)


def test_popup_filter_with_empty_prefix_restores_every_item(popup):
    popup.show_completions(make(("abc", "function"), ("abd", "function"), ("x", "class")), QPoint())
    popup.filter("abd")
    assert popup.count() == 1
    popup.filter("")
    assert popup.count() == 3


def test_popup_with_thousands_of_items_selects_the_first(popup):
    items = make(*[(f"nom_{i:05d}", "statement") for i in range(5000)])
    popup.show_completions(items, QPoint())
    assert popup.count() == 5000
    assert popup.current_completion().name == "nom_00000"


def test_popup_navigation_stops_at_both_ends(popup):
    popup.show_completions(make(("a", "function"), ("b", "function")), QPoint())
    popup.handle_key(key(Qt.Key.Key_Up))
    assert popup.current_completion().name == "a"
    for _ in range(5):
        popup.handle_key(key(Qt.Key.Key_Down))
    assert popup.current_completion().name == "b"


def test_popup_enter_with_nothing_listed_accepts_nothing(popup):
    accepted = []
    popup.accepted.connect(accepted.append)
    popup.show_completions([], QPoint())
    assert popup.handle_key(key(Qt.Key.Key_Return)) is True
    assert accepted == []


def test_popup_other_keys_are_not_consumed(popup):
    popup.show_completions(make(("a", "function")), QPoint())
    assert popup.handle_key(key(Qt.Key.Key_A)) is False


def test_popup_huge_docstring_is_cut_to_a_short_summary(popup):
    doc = "ligne\n" * 50_000
    item = Completion(name="f", complete="f", type="function", signature="f()", docstring=doc)
    popup.show_completions([item], QPoint())
    head, text = popup.docstring_text().split("\n")
    assert head == "f()" and text.startswith("ligne ligne") and text.endswith("…")


def test_popup_set_details_for_an_unknown_name_is_ignored(popup):
    popup.show_completions(make(("a", "function")), QPoint())
    popup.set_details("inconnu", "inconnu()", "doc")
    assert popup.current_completion() == make(("a", "function"))[0]


def test_popup_requests_details_once_per_name(popup):
    requested = []
    popup.details_requested.connect(lambda c: requested.append(c.name))
    popup.show_completions(make(("a", "function"), ("b", "function")), QPoint())
    popup.handle_key(key(Qt.Key.Key_Down))
    popup.handle_key(key(Qt.Key.Key_Up))
    popup.handle_key(key(Qt.Key.Key_Down))
    assert requested == ["a", "b"]


@pytest.mark.parametrize(
    "name, signature, docstring, expected",
    [
        ("f", "", "", "f"),
        ("f", "f(x)", "", "f(x)"),
        ("f", "", "  doc  ", "f\n\ndoc"),
        ("f", "f(x)", "f(x)", "f(x)"),
    ],
)
def test_doc_text_empty_parts(name, signature, docstring, expected):
    assert doc_text(name, signature, docstring) == expected


@pytest.mark.parametrize("kind, label", [("", ""), ("inconnu", "inconnu"), ("statement", "")])
def test_type_label_unknown_and_empty(kind, label):
    assert type_label(kind) == label


# --- EditorCompleter ---------------------------------------------------------------------


@pytest.fixture
def editor_setup(qtbot, engine):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    editor.show()
    completer = EditorCompleter(engine)
    completer.attach(editor)
    editor.setFocus()
    return editor, completer


def put(editor, text):
    editor.setText(text)
    last = editor.lines() - 1
    editor.setCursorPosition(last, len(editor.text(last)))


def test_editor_completes_accented_names(editor_setup, qtbot):
    editor, _ = editor_setup
    put(editor, "élève_unique = 1\nélève_u")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "élève_unique", timeout=WAIT_MS)


def test_editor_completes_at_the_end_of_a_very_long_line(editor_setup, qtbot):
    editor, _ = editor_setup
    prefix = "x = [" + ", ".join(["1"] * 3000) + "]; "
    put(editor, "import random\n" + prefix + "random.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1).endswith("random.randint"), timeout=WAIT_MS)


def test_editor_attach_twice_handles_tab_once(editor_setup, qtbot):
    editor, completer = editor_setup
    completer.attach(editor)
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text(1) == "random.randint", timeout=WAIT_MS)
    assert editor.text(1) == "random.randint"  # not "random.randintnt"


def test_editor_detach_of_an_unknown_editor_is_harmless(qtbot, engine):
    completer = EditorCompleter(engine)
    other = CodeEditor()
    qtbot.addWidget(other)
    completer.detach(other)


def test_editor_completion_lands_in_the_editor_that_asked(qtbot, engine):
    completer = EditorCompleter(engine)
    first, second = CodeEditor(), CodeEditor()
    for e in (first, second):
        qtbot.addWidget(e)
        e.show()
        completer.attach(e)
    put(first, "import random\nrandom.randi")
    put(second, "import random\nrandom.randi")
    first.setFocus()
    QTest.keyClick(first, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: first.text(1) == "random.randint", timeout=WAIT_MS)
    assert second.text(1) == "random.randi"


def test_editor_two_quick_tabs_insert_once(editor_setup, qtbot):
    editor, _ = editor_setup
    put(editor, "import random\nrandom.randi")
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    QTest.keyClick(editor, Qt.Key.Key_Tab)  # sent before the first reply arrives
    qtbot.waitUntil(lambda: editor.text(1).startswith("random.randint"), timeout=WAIT_MS)
    drain(qtbot, engine_of(editor_setup))
    assert editor.text(1) == "random.randint"  # the first reply is stale and ignored


def engine_of(setup):
    return setup[1]._engine


def drain(qtbot, engine):
    """Wait until the worker has answered every earlier request (it answers in order)."""
    with qtbot.waitSignal(
        engine.completions_ready, timeout=WAIT_MS, check_params_cb=lambda i, _items: i == -1
    ):
        engine.request(-1, "", 1, 0)


# --- ConsoleCompleter --------------------------------------------------------------------


@pytest.fixture
def console_setup(qtbot, engine):
    console = ConsoleWidget()
    qtbot.addWidget(console)
    console.show()
    console.show_prompt()
    completer = ConsoleCompleter(engine)
    completer.attach(console)
    console.setFocus()
    return console, completer


def last_line(console):
    return console.document().lastBlock().text()


def test_console_set_namespace_skips_items_without_a_name(console_setup):
    _console, completer = console_setup
    completer.set_namespace([{"type": "int"}, {"name": "ok"}, {"name": 3, "type": "int"}])
    assert completer._namespace == [("ok", ""), ("3", "int")]


def test_console_empty_namespace_clears_previous_names(console_setup, qtbot):
    console, completer = console_setup
    completer.set_namespace([{"name": "zz_valeur", "type": "int"}])
    completer.set_namespace([])
    QTest.keyClicks(console, "zz_v")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    drain(qtbot, completer._engine)
    assert last_line(console) == ">>> zz_v"


def test_console_completes_accented_namespace_names(console_setup, qtbot):
    console, completer = console_setup
    completer.set_namespace([{"name": "élève_unique", "type": "str"}])
    console.insertPlainText("élève_u")  # QTest.keyClicks aborts on non-ASCII characters
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> élève_unique", timeout=WAIT_MS)


def test_console_attach_to_a_second_console_detaches_the_first(qtbot, engine):
    completer = ConsoleCompleter(engine)
    first, second = ConsoleWidget(), ConsoleWidget()
    for c in (first, second):
        qtbot.addWidget(c)
        c.show()
        c.show_prompt()
    completer.attach(first)
    completer.attach(first)  # idempotent
    completer.attach(second)
    first.setFocus()
    QTest.keyClicks(first, "pri")
    QTest.keyClick(first, Qt.Key.Key_Tab)
    drain(qtbot, engine)
    assert "print" not in last_line(first)
    second.setFocus()
    QTest.keyClicks(second, "pri")
    QTest.keyClick(second, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(second) == ">>> print", timeout=WAIT_MS)


def test_console_huge_history_of_imports_still_completes(console_setup, qtbot, monkeypatch):
    console, _completer = console_setup
    history = ["import random"] + [f"x_{i} = {i}" for i in range(5000)]
    monkeypatch.setattr(console, "history", lambda: history)
    QTest.keyClicks(console, "random.randi")
    QTest.keyClick(console, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: last_line(console) == ">>> random.randint", timeout=WAIT_MS)


def test_console_tab_on_an_old_line_does_nothing(console_setup, qtbot):
    console, _completer = console_setup
    QTest.keyClicks(console, "pri")
    cursor = console.textCursor()
    cursor.movePosition(cursor.MoveOperation.Start)
    console.setTextCursor(cursor)  # not on the input line any more
    QTest.keyClick(console, Qt.Key.Key_Tab)  # left to the console, which types a tab
    drain(qtbot, console_setup[1]._engine)
    assert "print" not in last_line(console)
    assert not console_setup[1].popup.isVisible()
