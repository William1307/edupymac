"""Projet menu and Explorateur de projets, wired into the window."""

from PyQt6.QtWidgets import QFileDialog, QMessageBox

from edupymac.projects import Project


def test_projet_menu_items_are_edupythons(window):
    texts = [a.text().replace("&", "") for a in window.menus["project"].actions()]
    assert [t for t in texts if t] == [
        "Nouveau projet",
        "Ouvrir un projet...",
        "Projets Récents",
        "Sauvegarder le projet",
        "Sauvegarder le projet sous...",
        "Explorateur de projets",
    ]


def test_explorer_shows_the_project_tree(window, tmp_path):
    window.projects.add_files([str(tmp_path / "a.py")])
    tree = window.project_explorer.tree
    root = tree.topLevelItem(0)
    assert root.text(0) == "Sans nom"
    assert [root.child(i).text(0) for i in range(2)] == [
        "Fichiers",
        "Exécuter les Configurations",
    ]
    assert [i.text(0) for i in window.project_explorer.file_items()] == ["a.py"]


def test_save_as_then_reopen_from_recent(window, tmp_path, monkeypatch):
    target = tmp_path / "tp"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    window.projects.add_files([str(tmp_path / "a.py")])
    window.commands["save_project"].trigger()
    saved = tmp_path / "tp.edupyproj"
    assert saved.exists()
    assert window.settings.recent_projects() == [str(saved)]
    assert window.project_explorer.tree.topLevelItem(0).text(0) == "tp"
    window.commands["new_project"].trigger()  # saved: no question
    assert window.projects.project.files == []
    recent = window.menus["recent_projects"].actions()
    recent[0].trigger()
    assert window.projects.project.path == saved


def test_activating_a_file_opens_it(window, tmp_path):
    script = tmp_path / "a.py"
    script.write_text("x = 1\n", "utf-8")
    window.projects.add_files([str(script)])
    window.project_explorer.file_activated.emit(str(script))
    assert window.editing.current_path() == script


def test_bad_project_file_is_reported_not_raised(window, tmp_path):
    bad = tmp_path / "bad.edupyproj"
    bad.write_text("nope", "utf-8")
    assert not window.projects.open_project(str(bad))
    assert "Impossible d'ouvrir le projet" in window.statusBar().currentMessage()


def test_modified_project_asks_and_cancel_keeps_it(window, tmp_path, monkeypatch):
    window.projects.add_files([str(tmp_path / "a.py")])
    monkeypatch.setattr(window.projects, "_ask", lambda _title: "cancel")
    assert not window.projects.new_project()
    assert len(window.projects.project.files) == 1
    monkeypatch.setattr(window.projects, "_ask", lambda _title: "discard")
    assert window.projects.new_project()
    assert isinstance(window.projects.project, Project) and window.projects.project.files == []


def test_real_question_maps_buttons(window, monkeypatch):
    buttons = QMessageBox.StandardButton
    for button, answer in ((buttons.Save, "save"), (buttons.Discard, "discard")):
        monkeypatch.setattr(QMessageBox, "question", lambda *a, b=button, **k: b)
        assert window.projects._ask_save("projet x") == answer
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: buttons.Cancel)
    assert window.projects._ask_save("projet x") == "cancel"


def test_project_explorer_action_brings_the_panel_out(window):
    window.show()
    window.commands["project_explorer"].trigger()
    assert window.docks["projects"].isVisible()
