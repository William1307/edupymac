from edupymac.panels.file_explorer import FileExplorer


def make_tree(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "b.txt").write_text("hi")
    (tmp_path / "c.exe").write_text("")
    return tmp_path


def visible_names(explorer, qtbot):
    model = explorer._model
    root = model.index(str(explorer.root()))
    qtbot.waitUntil(lambda: model.rowCount(root) >= 3, timeout=3000)
    return {model.index(r, 0, root).data() for r in range(model.rowCount(root))}


def test_set_root_and_root(qtbot, tmp_path):
    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path)
    assert ex.root() == tmp_path


def test_filter_hides_other_extensions_but_shows_folders(qtbot, tmp_path):
    make_tree(tmp_path)
    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path)
    assert visible_names(ex, qtbot) == {"sub", "a.py", "b.txt"}


def test_double_click_file_emits_file_activated(qtbot, tmp_path):
    make_tree(tmp_path)
    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path)
    visible_names(ex, qtbot)
    model = ex._model
    index = model.index(str(tmp_path / "a.py"))
    with qtbot.waitSignal(ex.file_activated) as sig:
        ex._tree.doubleClicked.emit(index)
    assert sig.args == [str(tmp_path / "a.py")]


def test_double_click_folder_does_not_emit(qtbot, tmp_path):
    make_tree(tmp_path)
    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path)
    visible_names(ex, qtbot)
    with qtbot.assertNotEmitted(ex.file_activated):
        ex._tree.doubleClicked.emit(ex._model.index(str(tmp_path / "sub")))


def test_up_goes_to_parent(qtbot, tmp_path):
    make_tree(tmp_path)
    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path / "sub")
    ex.go_up()
    assert ex.root() == tmp_path


def test_home_goes_to_home_folder(qtbot, tmp_path):
    from pathlib import Path

    ex = FileExplorer()
    qtbot.addWidget(ex)
    ex.set_root(tmp_path)
    ex.go_home()
    assert ex.root() == Path.home()
