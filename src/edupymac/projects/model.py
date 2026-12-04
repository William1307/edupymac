"""A project: a named list of files, saved as a small JSON file next to them."""

from __future__ import annotations

import json
import os
from pathlib import Path

EXTENSION = ".edupyproj"
FILTER = f"Projet edupymac (*{EXTENSION})"
UNTITLED = "Sans nom"  # PyScripter's French name for a new project
_FORMAT = 1


class Project:
    """The files of a project. ``path`` is ``None`` until the project is saved."""

    def __init__(self, path: Path | None = None, files: list[Path] | None = None) -> None:
        self.path = path
        self.files: list[Path] = []
        self.modified = False
        for file in files or []:
            self.add(file)
        self.modified = False

    @property
    def name(self) -> str:
        return self.path.stem if self.path is not None else UNTITLED

    def add(self, file: str | Path) -> bool:
        """Add ``file`` (once). Returns ``True`` if it was not in the project yet."""
        file = Path(file).resolve()
        if file in self.files:
            return False
        self.files.append(file)
        self.modified = True
        return True

    def remove(self, file: str | Path) -> None:
        """Take ``file`` out of the project (the file itself is kept)."""
        file = Path(file).resolve()
        if file in self.files:
            self.files.remove(file)
            self.modified = True

    def save(self, path: str | Path | None = None) -> None:
        """Write the project, storing paths relative to its folder."""
        if path is not None:
            self.path = Path(path).resolve()
        if self.path is None:
            raise ValueError("a new project needs a file name")
        folder = self.path.parent
        data = {
            "edupymac_project": _FORMAT,
            "files": [Path(os.path.relpath(f, folder)).as_posix() for f in self.files],
        }
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
        self.modified = False

    @classmethod
    def load(cls, path: str | Path) -> Project:
        """Read a project file. Raises ``ValueError`` if it is not an edupymac project."""
        path = Path(path).resolve()
        try:
            data = json.loads(path.read_text("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"{path.name} n'est pas un projet edupymac") from error
        valid = (
            isinstance(data, dict)
            and data.get("edupymac_project") == _FORMAT
            and isinstance(data.get("files"), list)
        )
        if not valid:
            raise ValueError(f"{path.name} n'est pas un projet edupymac")
        files = data["files"]
        return cls(path, [path.parent / str(f) for f in files])
