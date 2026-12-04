"""The project file: a list of files stored relative to the project's folder."""

import json

import pytest

from edupymac.projects import UNTITLED, Project


def test_new_project_is_untitled_and_unmodified():
    project = Project()
    assert project.name == UNTITLED == "Sans nom"
    assert not project.modified


def test_add_once_and_remove(tmp_path):
    project = Project()
    assert project.add(tmp_path / "a.py")
    assert not project.add(tmp_path / "a.py")
    assert project.modified
    project.remove(tmp_path / "a.py")
    assert project.files == []


def test_save_and_load_round_trip_with_relative_paths(tmp_path):
    (tmp_path / "src").mkdir()
    project = Project(files=[tmp_path / "src" / "a.py", tmp_path / "b.py"])
    project.save(tmp_path / "tp.edupyproj")
    assert not project.modified
    data = json.loads((tmp_path / "tp.edupyproj").read_text("utf-8"))
    assert data["files"] == ["src/a.py", "b.py"]
    loaded = Project.load(tmp_path / "tp.edupyproj")
    assert loaded.name == "tp"
    assert loaded.files == [(tmp_path / "src" / "a.py").resolve(), (tmp_path / "b.py").resolve()]
    assert not loaded.modified


@pytest.mark.parametrize("text", ["not json", "[1, 2]", '{"files": []}', '{"edupymac_project": 1}'])
def test_load_rejects_what_is_not_a_project(tmp_path, text):
    path = tmp_path / "x.edupyproj"
    path.write_text(text, "utf-8")
    with pytest.raises(ValueError):
        Project.load(path)


def test_saving_an_untitled_project_needs_a_name():
    with pytest.raises(ValueError):
        Project().save()
