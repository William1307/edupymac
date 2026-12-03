"""DB Browser for SQLite: find it, launch it, or explain how to install it."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QProcess, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox, QWidget

SQLITE_DOWNLOAD_URL = "https://sqlitebrowser.org/dl/"
APP_NAME = "DB Browser for SQLite.app"
SYSTEM_APPLICATIONS = Path("/Applications")


def find_sqlite_browser(search_dirs: list[Path] | None = None) -> Path | None:
    """Return the path of ``DB Browser for SQLite.app``, or ``None`` if not installed."""
    if search_dirs is None:
        search_dirs = [SYSTEM_APPLICATIONS, Path.home() / "Applications"]
    for folder in search_dirs:
        candidate = Path(folder) / APP_NAME
        if candidate.exists():
            return candidate
    return None


def launch_sqlite_browser(db_path: str | None = None, app: Path | None = None) -> bool:
    """Run ``open -a <app> [db_path]`` detached. Return ``False`` if the app is missing."""
    if app is None:
        app = find_sqlite_browser()
    if app is None:
        return False
    args = ["-a", str(app)]
    if db_path:
        args.append(db_path)
    started, _pid = QProcess.startDetached("open", args)
    return bool(started)


def show_sqlite_browser_missing(parent: QWidget | None) -> None:
    """Tell the user that DB Browser for SQLite is missing and offer to download it."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle("SQLite Database Browser")
    box.setText("DB Browser for SQLite n'est pas installé.")
    box.setInformativeText(
        "Téléchargez-le sur sqlitebrowser.org, ouvrez l'image disque, puis glissez "
        "« DB Browser for SQLite » dans le dossier Applications."
    )
    download = box.addButton("Télécharger…", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Fermer", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is download:
        QDesktopServices.openUrl(QUrl(SQLITE_DOWNLOAD_URL))
