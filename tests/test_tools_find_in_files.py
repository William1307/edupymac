"""Tests for « Rechercher dans les fichiers »."""

from __future__ import annotations

from pathlib import Path

from edupymac.tools import FindInFilesDialog, search_files


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_matches_report_absolute_path_and_line_number(tmp_path: Path) -> None:
    script = _write(tmp_path / "a.py", "x = 1\nprint('Bonjour')\n\nprint(x)\n")
    results = search_files(tmp_path, "print")
    assert results == [
        (str(script.resolve()), 2, "print('Bonjour')"),
        (str(script.resolve()), 4, "print(x)"),
    ]


def test_search_is_case_insensitive_by_default(tmp_path: Path) -> None:
    _write(tmp_path / "a.py", "Hello\nhello\nHELLO\nbye\n")
    assert [number for _, number, _ in search_files(tmp_path, "hello")] == [1, 2, 3]


def test_case_sensitive_search_only_matches_exact_case(tmp_path: Path) -> None:
    _write(tmp_path / "a.py", "Hello\nhello\nHELLO\n")
    results = search_files(tmp_path, "hello", case_sensitive=True)
    assert [number for _, number, _ in results] == [2]


def test_pattern_filters_file_names(tmp_path: Path) -> None:
    _write(tmp_path / "a.py", "needle\n")
    _write(tmp_path / "b.txt", "needle\n")
    results = search_files(tmp_path, "needle")
    assert [Path(path).name for path, _, _ in results] == ["a.py"]
    results = search_files(tmp_path, "needle", pattern="*.txt")
    assert [Path(path).name for path, _, _ in results] == ["b.txt"]


def test_hidden_dirs_and_pycache_are_skipped(tmp_path: Path) -> None:
    _write(tmp_path / "visible.py", "needle\n")
    _write(tmp_path / ".hidden" / "h.py", "needle\n")
    _write(tmp_path / "__pycache__" / "c.py", "needle\n")
    _write(tmp_path / ".venv" / "v.py", "needle\n")
    _write(tmp_path / "node_modules" / "n.py", "needle\n")
    results = search_files(tmp_path, "needle")
    assert [Path(path).name for path, _, _ in results] == ["visible.py"]


def test_empty_text_returns_nothing(tmp_path: Path) -> None:
    _write(tmp_path / "a.py", "anything\n")
    assert search_files(tmp_path, "") == []


def test_dialog_getters_return_what_was_passed_and_typed(qtbot) -> None:
    dialog = FindInFilesDialog(folder="/tmp/projet", text="boucle")
    qtbot.addWidget(dialog)
    assert dialog.text() == "boucle"
    assert dialog.folder() == "/tmp/projet"
    assert dialog.pattern() == "*.py"
    assert dialog.case_sensitive() is False

    dialog._text_edit.setText("print")
    dialog._folder_edit.setText("/tmp/autre")
    dialog._pattern_edit.setText("*.txt")
    dialog._case_check.setChecked(True)
    assert dialog.text() == "print"
    assert dialog.folder() == "/tmp/autre"
    assert dialog.pattern() == "*.txt"
    assert dialog.case_sensitive() is True
