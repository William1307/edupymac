import pytest

from edupymac.editor import CodeEditor, EditorTabs


@pytest.fixture
def answers():
    return []


@pytest.fixture
def tabs(qtbot, answers):
    """Tabs whose confirm_discard pops canned answers and records the titles asked."""
    asked = []

    def confirm(title):
        asked.append(title)
        return answers.pop(0)

    widget = EditorTabs(confirm_discard=confirm)
    widget.asked = asked
    qtbot.addWidget(widget)
    widget.show()
    return widget


def test_new_documents_get_numbered_titles(tabs):
    a = tabs.new_document()
    b = tabs.new_document()
    assert isinstance(a, CodeEditor)
    assert [tabs.title_of(a), tabs.title_of(b)] == ["module1", "module2"]
    assert tabs.tabText(0) == "module1"
    assert tabs.editors() == [a, b]
    assert tabs.current_editor() is b
    assert tabs.path_of(a) is None


def test_new_document_with_text_and_title(tabs):
    ed = tabs.new_document("x = 1\n", title="essai")
    assert ed.text() == "x = 1\n"
    assert not ed.isModified()
    assert tabs.tabText(0) == "essai"


def test_open_file_reads_utf8_and_signals(tabs, tmp_path, qtbot):
    path = tmp_path / "a.py"
    path.write_text("print('é')\n", encoding="utf-8")
    with qtbot.waitSignal(tabs.file_opened) as blocker:
        ed = tabs.open_file(path)
    assert blocker.args == [str(path)]
    assert ed.text() == "print('é')\n"
    assert tabs.path_of(ed) == path
    assert tabs.tabText(0) == "a.py"
    assert tabs.tabToolTip(0) == str(path)
    assert not ed.isModified()


def test_open_file_falls_back_to_latin1(tabs, tmp_path):
    path = tmp_path / "l.py"
    path.write_bytes("# café\n".encode("latin-1"))
    assert tabs.open_file(path).text() == "# café\n"


def test_open_same_file_focuses_existing_tab(tabs, tmp_path):
    path = tmp_path / "a.py"
    path.write_text("a\n")
    first = tabs.open_file(path)
    tabs.new_document()
    again = tabs.open_file(str(path))
    assert again is first
    assert tabs.count() == 2
    assert tabs.current_editor() is first


def test_modified_tab_has_star_suffix(tabs):
    ed = tabs.new_document()
    ed.setText("x")
    assert tabs.tabText(0) == "module1 *"
    assert tabs.title_of(ed) == "module1"
    ed.setModified(False)
    assert tabs.tabText(0) == "module1"


def test_modified_changed_forwarded_for_current_editor_only(tabs, qtbot):
    first = tabs.new_document()
    second = tabs.new_document()
    got = []
    tabs.modified_changed.connect(got.append)
    first.setText("a")  # not the current editor
    assert got == []
    second.setText("b")
    assert got == [True]


def test_save_as_path_writes_file_and_renames(tabs, tmp_path, qtbot):
    ed = tabs.new_document("print(1)\n")
    path = tmp_path / "prog.py"
    with qtbot.waitSignal(tabs.file_saved) as blocker:
        assert tabs.save_as(ed, path)
    assert blocker.args == [str(path)]
    assert path.read_text(encoding="utf-8") == "print(1)\n"
    assert tabs.path_of(ed) == path
    assert tabs.tabText(0) == "prog.py"
    assert not ed.isModified()


def test_save_writes_to_existing_path(tabs, tmp_path):
    path = tmp_path / "a.py"
    path.write_text("old\n")
    ed = tabs.open_file(path)
    ed.setText("new\n")
    assert tabs.save()
    assert path.read_text() == "new\n"
    assert not ed.isModified()


def test_save_untitled_goes_through_save_as(tabs, tmp_path, monkeypatch):
    target = tmp_path / "u.py"
    monkeypatch.setattr(
        "edupymac.editor.tabs.QFileDialog.getSaveFileName", lambda *a, **k: (str(target), "")
    )
    ed = tabs.new_document("z\n")
    assert tabs.save(ed)
    assert target.read_text() == "z\n"


def test_save_as_dialog_cancel_returns_false(tabs, monkeypatch):
    monkeypatch.setattr(
        "edupymac.editor.tabs.QFileDialog.getSaveFileName", lambda *a, **k: ("", "")
    )
    ed = tabs.new_document("z\n")
    assert not tabs.save_as(ed)
    assert ed.isModified() or tabs.path_of(ed) is None


def test_save_dialog_adds_py_suffix(tabs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        "edupymac.editor.tabs.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(tmp_path / "noext"), ""),
    )
    ed = tabs.new_document("z\n")
    assert tabs.save_as(ed)
    assert tabs.path_of(ed) == tmp_path / "noext.py"


def test_save_all(tabs, tmp_path):
    p1, p2 = tmp_path / "1.py", tmp_path / "2.py"
    p1.write_text("")
    p2.write_text("")
    a, b = tabs.open_file(p1), tabs.open_file(p2)
    a.setText("A")
    b.setText("B")
    assert tabs.save_all()
    assert (p1.read_text(), p2.read_text()) == ("A", "B")


def test_close_unmodified_does_not_ask(tabs):
    ed = tabs.new_document()
    assert tabs.close_editor(ed)
    assert tabs.count() == 0
    assert tabs.asked == []
    assert tabs.current_editor() is None


def test_close_modified_discard(tabs, answers):
    ed = tabs.new_document()
    ed.setText("x")
    answers.append("discard")
    assert tabs.close_editor(ed)
    assert tabs.asked == ["module1"]
    assert tabs.count() == 0


def test_close_modified_cancel_keeps_tab(tabs, answers):
    ed = tabs.new_document()
    ed.setText("x")
    answers.append("cancel")
    assert not tabs.close_editor(ed)
    assert tabs.count() == 1


def test_close_modified_save_writes_then_closes(tabs, answers, tmp_path):
    path = tmp_path / "s.py"
    path.write_text("")
    ed = tabs.open_file(path)
    ed.setText("saved\n")
    answers.append("save")
    assert tabs.close_editor(ed)
    assert path.read_text() == "saved\n"
    assert tabs.count() == 0


def test_close_save_cancelled_in_dialog_keeps_tab(tabs, answers, monkeypatch):
    monkeypatch.setattr(
        "edupymac.editor.tabs.QFileDialog.getSaveFileName", lambda *a, **k: ("", "")
    )
    ed = tabs.new_document()
    ed.setText("x")
    answers.append("save")
    assert not tabs.close_editor(ed)
    assert tabs.count() == 1


def test_tab_close_button_goes_through_close_editor(tabs, answers):
    ed = tabs.new_document()
    ed.setText("x")
    answers.append("cancel")
    tabs.tabCloseRequested.emit(0)
    assert tabs.count() == 1


def test_close_all_stops_on_cancel(tabs, answers):
    a = tabs.new_document()
    b = tabs.new_document()
    a.setText("1")
    b.setText("2")
    answers.extend(["discard", "cancel"])
    assert not tabs.close_all()
    assert tabs.editors() == [b]
    answers.append("discard")
    assert tabs.close_all()
    assert tabs.count() == 0


def test_current_editor_changed_signal(tabs, qtbot):
    a = tabs.new_document()
    b = tabs.new_document()
    with qtbot.waitSignal(tabs.current_editor_changed) as blocker:
        tabs.setCurrentIndex(0)
    assert blocker.args == [a]
    tabs.close_editor(b)
    with qtbot.waitSignal(tabs.current_editor_changed) as blocker:
        tabs.close_editor(a)
    assert blocker.args == [None]


def test_cursor_moved_forwarded_from_current_editor(tabs, qtbot):
    ed = tabs.new_document("abc\ndef\n")
    with qtbot.waitSignal(tabs.cursor_moved) as blocker:
        ed.setCursorPosition(1, 2)
    assert blocker.args == [2, 3]


def test_zoom_requested_forwarded(tabs, qtbot):
    ed = tabs.new_document()
    with qtbot.waitSignal(tabs.zoom_requested) as blocker:
        ed.zoom_requested.emit(1)
    assert blocker.args == [1]


def test_default_confirm_discard_is_french_message_box(qtbot, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    seen = {}

    def fake_exec(box):
        seen["text"] = box.text()
        seen["buttons"] = [b.text() for b in box.buttons()]
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(
        QMessageBox,
        "clickedButton",
        lambda self: next(b for b in self.buttons() if b.text() == "Ne pas enregistrer"),
    )
    tabs = EditorTabs()
    qtbot.addWidget(tabs)
    ed = tabs.new_document()
    ed.setText("x")
    assert tabs.close_editor(ed)  # the stubbed click is "Ne pas enregistrer"
    assert seen["text"] == "Enregistrer les modifications de « module1 » ?"
    assert sorted(seen["buttons"]) == ["Annuler", "Enregistrer", "Ne pas enregistrer"]
