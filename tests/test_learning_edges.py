"""Edge cases for the examples catalogue and the lycee help dialog."""

import pytest

from edupymac.learning import examples as examples_module
from edupymac.learning import help_dialog
from edupymac.learning.examples import list_examples
from edupymac.learning.help_dialog import LyceeHelpDialog
from edupymac.learning.lycee_reference import LYCEE_FUNCTIONS, LyceeFunction

# --- list_examples() ---------------------------------------------------------------------


@pytest.fixture
def fake_root(tmp_path, monkeypatch):
    monkeypatch.setattr(examples_module, "_ROOT", tmp_path)
    return tmp_path


def test_no_example_folders_gives_an_empty_catalogue(fake_root):
    assert list_examples() == []


def test_an_empty_example_file_is_listed_under_its_file_name(fake_root):
    (fake_root / "bases").mkdir()
    (fake_root / "bases" / "01_vide.py").write_text("", encoding="utf-8")
    [example] = list_examples()
    assert example.title == "01_vide"


def test_a_file_without_a_title_line_is_listed_under_its_file_name(fake_root):
    (fake_root / "bases").mkdir()
    (fake_root / "bases" / "02_sans_titre.py").write_text("print(1)\n", encoding="utf-8")
    [example] = list_examples()
    assert example.title == "02_sans_titre"


def test_examples_in_a_long_folder_path_are_found(tmp_path, monkeypatch):
    root = tmp_path
    for i in range(4):
        root = root / f"un dossier d'exemples très long numéro {i} avec des espaces"
    (root / "tortue").mkdir(parents=True)
    (root / "tortue" / "01_x.py").write_text("# Titre : Long\n", encoding="utf-8")
    monkeypatch.setattr(examples_module, "_ROOT", root)
    [example] = list_examples()
    assert (example.title, example.category) == ("Long", "Tortue")
    assert example.read_text() == "# Titre : Long\n"


def test_accented_category_reads_from_its_ascii_folder(fake_root):
    (fake_root / "lycee").mkdir()
    (fake_root / "lycee" / "01_a.py").write_text("# Titre : Accent\n", encoding="utf-8")
    assert [(e.category, e.title) for e in list_examples()] == [("Lycée", "Accent")]


def test_non_python_files_are_ignored(fake_root):
    (fake_root / "bases").mkdir()
    (fake_root / "bases" / "notes.txt").write_text("# Titre : Non\n", encoding="utf-8")
    assert list_examples() == []


# --- LyceeHelpDialog ---------------------------------------------------------------------


@pytest.fixture
def dialog(qtbot):
    dlg = LyceeHelpDialog()
    qtbot.addWidget(dlg)
    return dlg


def listed(dlg):
    return [dlg._list.item(i).text() for i in range(dlg._list.count())]


@pytest.mark.parametrize("name", ["", " ", LYCEE_FUNCTIONS[0].name + " "])
def test_select_rejects_empty_or_padded_names(dialog, name):
    assert dialog.select(name) is False


def test_search_with_only_spaces_lists_everything(dialog):
    dialog._search.setText("     ")
    assert len(listed(dialog)) == len(LYCEE_FUNCTIONS)


def test_search_with_a_huge_text_lists_nothing(dialog):
    dialog._search.setText("z" * 10_000)
    assert listed(dialog) == []


def test_search_is_case_insensitive(dialog):
    name = LYCEE_FUNCTIONS[0].name
    dialog._search.setText(name.upper())
    assert name in listed(dialog)


def test_select_every_function_in_turn(dialog):
    for f in LYCEE_FUNCTIONS:
        assert dialog.select(f.name) is True
        assert dialog._list.currentItem().text() == f.name


def test_details_escape_html(monkeypatch):
    fake = LyceeFunction(
        name="f", signature="f(<b>)", description="a < b & c", example="print('<i>')"
    )
    html = help_dialog._render(fake)
    assert "<b>)" not in html and "&lt;b&gt;" in html
    assert "a &lt; b &amp; c" in html
    assert "&lt;i&gt;" in html
