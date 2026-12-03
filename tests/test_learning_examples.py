import subprocess
import sys

import pytest

from edupymac.learning.examples import EXAMPLE_CATEGORIES, Example, list_examples

CATEGORIES = ("Bases", "Lycée", "Tortue", "Graphiques", "Interfaces", "Fichiers")


def test_categories_in_contract_order():
    assert EXAMPLE_CATEGORIES == CATEGORIES


def test_about_fourteen_examples_covering_every_category():
    examples = list_examples()
    assert 12 <= len(examples) <= 16
    assert {e.category for e in examples} == set(CATEGORIES)


def test_ordered_by_category_then_file_name():
    examples = list_examples()
    keys = [(CATEGORIES.index(e.category), e.path.name) for e in examples]
    assert keys == sorted(keys)


def test_example_is_frozen_dataclass_with_read_text():
    example = list_examples()[0]
    assert isinstance(example, Example)
    assert example.path.is_file()
    assert example.read_text() == example.path.read_text(encoding="utf-8")
    with pytest.raises(AttributeError):
        example.title = "autre"  # type: ignore[misc]


@pytest.mark.parametrize("example", list_examples(), ids=lambda e: e.path.name)
def test_first_line_is_french_title_and_example_compiles(example):
    first = example.read_text().splitlines()[0]
    assert first.startswith("# Titre : ")
    assert example.title == first.removeprefix("# Titre : ").strip() != ""
    compile(example.read_text(), str(example.path), "exec")


def test_titles_are_unique():
    titles = [e.title for e in list_examples()]
    assert len(titles) == len(set(titles))


def test_category_specific_imports():
    for e in list_examples():
        text = e.read_text()
        if e.category == "Lycée":
            assert "from lycee import *" in text
        if e.category == "Graphiques":
            assert "matplotlib" in text
        if e.category == "Interfaces":
            assert "tkinter" in text
        if e.category == "Tortue":
            assert "turtle" in text
        if e.category == "Fichiers":
            assert "csv" in text or "sqlite3" in text


@pytest.mark.parametrize(
    "example",
    [e for e in list_examples() if e.category in ("Bases", "Fichiers")],
    ids=lambda e: e.path.name,
)
def test_headless_examples_run_successfully(example, tmp_path):
    result = subprocess.run(
        [sys.executable, str(example.path)],
        cwd=tmp_path,
        input="7\n" * 10,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
