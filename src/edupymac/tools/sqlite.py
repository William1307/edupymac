"""DB Browser for SQLite: find it, install it (bundled or downloaded), launch it."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QProcess, QStandardPaths, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox, QProgressDialog, QWidget

SQLITE_DOWNLOAD_URL = "https://sqlitebrowser.org/dl/"
APP_NAME = "DB Browser for SQLite.app"
SYSTEM_APPLICATIONS = Path("/Applications")
# Official universal (arm64 + x86_64) build, notarized. Bump both lines together.
DMG_URL = (
    "https://github.com/sqlitebrowser/sqlitebrowser/releases/download/"
    "v3.13.1/DB.Browser.for.SQLite-v3.13.1.dmg"
)
DMG_SHA256 = "a641cfbfcc2ce609f07de44a35134dab53485ecc18e6d9afa297b514d74bd75e"
_CHUNK = 1 << 16


class InstallError(Exception):
    """The install failed; the message is French and shown to the user."""


class InstallCancelled(InstallError):
    """The user cancelled the install."""


def data_dir() -> Path:
    """edupymac's own data folder, where a downloaded copy goes."""
    location = QStandardPaths.StandardLocation.AppDataLocation
    return Path(QStandardPaths.writableLocation(location))


def find_sqlite_browser(search_dirs: list[Path] | None = None) -> Path | None:
    """Return the path of ``DB Browser for SQLite.app``, or ``None`` if not installed.

    By default: the copy bundled in edupymac.app (``Contents/Helpers``), edupymac's data
    folder, then ``/Applications`` and ``~/Applications``.
    """
    if search_dirs is None:
        search_dirs = [
            Path(sys.executable).resolve().parents[1] / "Helpers",
            data_dir(),
            SYSTEM_APPLICATIONS,
            Path.home() / "Applications",
        ]
    for folder in search_dirs:
        candidate = Path(folder) / APP_NAME
        if candidate.exists():
            return candidate
    return None


def install_sqlite_browser(
    dest: str | Path,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    url: str = DMG_URL,
    sha256: str = DMG_SHA256,
) -> Path:
    """Download the official dmg, check its SHA-256, copy the app into ``dest``.

    ``progress(done, total)`` gets byte counts (``total`` is 0 when unknown). Raises
    ``InstallError`` (``InstallCancelled`` when ``cancelled()`` turns true) and then
    leaves no partial files behind. Returns the installed app's path.
    """
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    app = dest / APP_NAME
    partial = dest / (APP_NAME + ".partial")
    work = Path(tempfile.mkdtemp(prefix="edupy-sqlite-"))
    try:
        dmg = work / "sqlitebrowser.dmg"
        digest = hashlib.sha256()
        try:
            with urllib.request.urlopen(url, timeout=30) as response, dmg.open("wb") as out:
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                while chunk := response.read(_CHUNK):
                    if cancelled():
                        raise InstallCancelled("installation annulée.")
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        except OSError as e:
            raise InstallError("téléchargement impossible, vérifiez la connexion Internet.") from e
        if digest.hexdigest() != sha256:  # trust boundary: never run what we did not pin
            raise InstallError("le fichier téléchargé n'est pas celui attendu.")
        mount = work / "mnt"
        mount.mkdir()
        try:
            run = {"check": True, "capture_output": True}
            subprocess.run(
                ["hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen", "-quiet"]
                + ["-mountpoint", str(mount), str(dmg)],
                **run,
            )
            try:
                shutil.rmtree(partial, ignore_errors=True)
                subprocess.run(["ditto", f"{mount}/{APP_NAME}", str(partial)], **run)
            finally:
                subprocess.run(["hdiutil", "detach", "-force", "-quiet", str(mount)], check=False)
            shutil.rmtree(app, ignore_errors=True)
            partial.rename(app)
        except (OSError, subprocess.CalledProcessError) as e:
            raise InstallError("impossible de copier l'application.") from e
        return app
    finally:
        shutil.rmtree(partial, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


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


def show_sqlite_browser_missing(parent: QWidget | None, error: str = "") -> None:
    """Tell the user that DB Browser for SQLite is missing and offer to download it.

    ``error`` is why the automatic install failed, if it did.
    """
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle("SQLite Database Browser")
    box.setText("DB Browser for SQLite n'est pas installé.")
    info = (
        "Téléchargez-le sur sqlitebrowser.org, ouvrez l'image disque, puis glissez "
        "« DB Browser for SQLite » dans le dossier Applications."
    )
    if error:
        info = f"L'installation automatique a échoué : {error}\n\n{info}"
    box.setInformativeText(info)
    download = box.addButton("Télécharger…", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Fermer", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is download:
        QDesktopServices.openUrl(QUrl(SQLITE_DOWNLOAD_URL))


class _InstallThread(QThread):
    progress = pyqtSignal(int, int)  # bytes done, total (0 = unknown)
    done = pyqtSignal(str, str)  # app path, French error ("" when it worked)

    def __init__(self, dest: Path, parent: QWidget) -> None:
        super().__init__(parent)
        self.dest = dest

    def run(self) -> None:
        try:
            app = install_sqlite_browser(
                self.dest, self.progress.emit, self.isInterruptionRequested
            )
        except InstallError as e:
            self.done.emit("", str(e))
        else:
            self.done.emit(str(app), "")


class SqliteInstallDialog(QProgressDialog):
    """Installs DB Browser for SQLite into edupymac's data folder, then launches it.

    The download and copy run on a worker thread; Annuler stops them.
    """

    installed = pyqtSignal(str)  # the installed app's path

    def __init__(self, parent: QWidget | None = None, dest: Path | None = None) -> None:
        super().__init__("Installation de DB Browser for SQLite…", "Annuler", 0, 0, parent)
        self.setWindowTitle("SQLite Database Browser")
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setMinimumDuration(0)
        self.setAutoClose(False)
        self.setAutoReset(False)
        self._thread = _InstallThread(dest or data_dir(), self)
        self._thread.progress.connect(self._on_progress)
        self._thread.done.connect(self._on_done)
        self.canceled.connect(self._on_cancel)
        self._cancelled = False

    def start(self) -> None:
        """Show the dialog and start installing (just raise it if already running)."""
        self.show()
        self.raise_()
        if not self.is_running():
            self._cancelled = False
            self.setRange(0, 0)
            self._thread.start()  # also clears a previous run's interruption request

    def is_running(self) -> bool:
        """True while the install thread works."""
        return self._thread.isRunning()

    def stop(self) -> None:
        """Cancel and wait for the worker (call before the app quits)."""
        self._on_cancel()
        self._thread.wait()

    def _on_cancel(self) -> None:
        self._cancelled = True
        self._thread.requestInterruption()

    def _on_progress(self, done: int, total: int) -> None:
        if total:
            self.setMaximum(total)
            self.setValue(done)

    def _on_done(self, app: str, error: str) -> None:
        self.hide()
        if self._cancelled:
            return  # the user pressed Annuler
        if error:
            show_sqlite_browser_missing(self.parentWidget(), error)
            return
        launch_sqlite_browser(app=Path(app))
        self.installed.emit(app)
