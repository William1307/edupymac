"""Catalogue of the bundled example programs (Exemples menu)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

EXAMPLE_CATEGORIES: tuple[str, ...] = (
    "Bases",
    "Lycée",
    "Tortue",
    "Graphiques",
    "Interfaces",
    "Fichiers",
)

_ROOT = Path(__file__).parent / "examples"
# Folder names are ASCII; the displayed category carries the accent.
_FOLDERS = {"Lycée": "lycee"}
_TITLE_PREFIX = "# Titre :"


@dataclass(frozen=True)
class Example:
    """One example program."""

    title: str
    category: str
    path: Path

    def read_text(self) -> str:
        """Return the source of the example."""
        return self.path.read_text(encoding="utf-8")


def list_examples() -> list[Example]:
    """All examples, ordered by category then file name."""
    found: list[Example] = []
    for category in EXAMPLE_CATEGORIES:
        folder = _ROOT / _FOLDERS.get(category, category.lower())
        for path in sorted(folder.glob("*.py")):
            first = path.read_text(encoding="utf-8").splitlines()[0]
            title = first.removeprefix(_TITLE_PREFIX).strip()
            found.append(Example(title, category, path))
    return found
