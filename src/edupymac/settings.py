"""Persistent user settings (window layout, font size, theme, author, recent files)."""

from PyQt6.QtCore import QByteArray, QObject, QSettings, pyqtSignal

from edupymac import APP_NAME, ORG_NAME

DEFAULT_FONT_SIZE = 13
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 40
MAX_RECENT_FILES = 10
THEMES = ("automatique", "sombre", "clair")
DEFAULT_THEME = "automatique"  # follows macOS: EduPython's dark style in dark mode


class Settings(QObject):
    """Typed access to QSettings. Emits signals when values the UI reacts to change."""

    font_size_changed = pyqtSignal(int)
    theme_changed = pyqtSignal(str)
    recent_files_changed = pyqtSignal()
    recent_projects_changed = pyqtSignal()

    def __init__(self, qsettings: QSettings | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._s = qsettings if qsettings is not None else QSettings(ORG_NAME, APP_NAME)

    # --- window layout -------------------------------------------------
    def window_geometry(self) -> QByteArray | None:
        value = self._s.value("window/geometry")
        return value if isinstance(value, QByteArray) else None

    def window_state(self) -> QByteArray | None:
        value = self._s.value("window/state")
        return value if isinstance(value, QByteArray) else None

    def save_window(self, geometry: QByteArray, state: QByteArray) -> None:
        self._s.setValue("window/geometry", geometry)
        self._s.setValue("window/state", state)
        self._s.sync()

    def clear_window(self) -> None:
        self._s.remove("window")
        self._s.sync()

    # --- font size -----------------------------------------------------
    def font_size(self) -> int:
        try:
            size = int(self._s.value("editor/font_size", DEFAULT_FONT_SIZE))
        except (TypeError, ValueError):
            size = DEFAULT_FONT_SIZE
        return max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, size))

    def set_font_size(self, size: int) -> None:
        size = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, size))
        if size == self.font_size() and self._s.contains("editor/font_size"):
            return
        self._s.setValue("editor/font_size", size)
        self.font_size_changed.emit(size)

    # --- theme and author ----------------------------------------------
    def theme(self) -> str:
        value = str(self._s.value("editor/theme", DEFAULT_THEME))
        return value if value in THEMES else DEFAULT_THEME

    def set_theme(self, theme: str) -> None:
        if theme not in THEMES:
            raise ValueError(f"Unknown theme: {theme!r}")
        if theme == self.theme():
            return
        self._s.setValue("editor/theme", theme)
        self.theme_changed.emit(theme)

    def author(self) -> str:
        """Name for the new-file header; empty means the login name."""
        return str(self._s.value("editor/author", "")).strip()

    def set_author(self, author: str) -> None:
        self._s.setValue("editor/author", author.strip())

    # --- recent files --------------------------------------------------
    def recent_files(self) -> list[str]:
        value = self._s.value("files/recent", [])
        if isinstance(value, str):  # QSettings returns a bare str for one-element lists
            value = [value]
        return [str(v) for v in value or []]

    def add_recent_file(self, path: str) -> None:
        files = [p for p in self.recent_files() if p != path]
        files.insert(0, path)
        self._s.setValue("files/recent", files[:MAX_RECENT_FILES])
        self.recent_files_changed.emit()

    def clear_recent_files(self) -> None:
        self._s.setValue("files/recent", [])
        self.recent_files_changed.emit()

    # --- recent projects (Projet → Projets Récents) ---------------------
    def recent_projects(self) -> list[str]:
        value = self._s.value("projects/recent", [])
        if isinstance(value, str):
            value = [value]
        return [str(v) for v in value or []]

    def add_recent_project(self, path: str) -> None:
        projects = [p for p in self.recent_projects() if p != path]
        projects.insert(0, path)
        self._s.setValue("projects/recent", projects[:MAX_RECENT_FILES])
        self.recent_projects_changed.emit()

    # --- everything ----------------------------------------------------
    def reset(self) -> None:
        """Forget every setting (Outils → Réinitialiser edupymac) and tell the UI."""
        self._s.clear()
        self._s.sync()
        self.font_size_changed.emit(self.font_size())
        self.theme_changed.emit(self.theme())
        self.recent_files_changed.emit()
        self.recent_projects_changed.emit()
