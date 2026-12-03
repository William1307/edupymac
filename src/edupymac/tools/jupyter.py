"""Jupyter Notebook: a server wrapper and the « Jupyter » dialog."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from edupymac.tools.pip import PipInstaller, _utf8_decoder

_URL_RE = re.compile(r"https?://(?:localhost|127\.0\.0\.1|\[::1\])[^\s]*")
_START_LABEL = "Démarrer le serveur Jupyter"
_STOP_LABEL = "Arrêter le serveur"


class JupyterServer(QObject):
    """Run ``python -m notebook`` and report the URL found in its log."""

    output = pyqtSignal(str)
    started = pyqtSignal(str)
    stopped = pyqtSignal()

    def __init__(self, python: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._python = python
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._on_ready_read)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._running = False
        self._url_found = False
        self._log = ""
        self._decoder = _utf8_decoder()

    def is_installed(self) -> bool:
        """Whether ``import notebook`` works with this interpreter (short timeout)."""
        try:
            result = subprocess.run(
                [self._python, "-c", "import notebook"],
                capture_output=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return result.returncode == 0

    def start(self, folder: Path) -> bool:
        """Start the server in ``folder``. Return ``False`` if it can't be started."""
        if self._running:
            return False
        self._url_found = False
        self._log = ""
        self._decoder = _utf8_decoder()
        self._running = True
        # --no-browser: the dialog opens the URL itself, once, from the log.
        self._process.start(
            self._python, ["-m", "notebook", "--notebook-dir", str(folder), "--no-browser"]
        )
        if not self._process.waitForStarted(5000):
            self._running = False
            return False
        return True

    def stop(self) -> None:
        """Stop the server; ``stopped`` follows once the process has ended."""
        if not self._running:
            return
        self._process.terminate()
        if not self._process.waitForFinished(3000):
            self._process.kill()
            self._process.waitForFinished(3000)

    def is_running(self) -> bool:
        """Whether the server process is alive."""
        return self._running

    def _on_ready_read(self, final: bool = False) -> None:
        # Incremental: a multi-byte character may be cut across two reads.
        text = self._decoder.decode(bytes(self._process.readAllStandardOutput()), final)
        if not text:
            return
        self.output.emit(text)
        if self._url_found:
            return
        self._log += text
        match = _URL_RE.search(self._log)
        # A character after the match means the URL is complete (not cut mid-chunk).
        if match and match.end() < len(self._log):
            self._url_found = True
            self.started.emit(match.group(0))

    def _on_finished(self, _code: int, _status: QProcess.ExitStatus) -> None:
        self._on_ready_read(final=True)
        if self._running:
            self._running = False
            self.stopped.emit()

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._running = False


class JupyterDialog(QDialog):
    """Choose a working folder, start or stop the server, and install ``notebook``."""

    output = pyqtSignal(str)

    def __init__(
        self,
        server: JupyterServer,
        python: str,
        folder: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Jupyter")
        self.resize(520, 160)
        self._server = server
        self._installer = PipInstaller(python, self)
        self._installer.output.connect(self.output)
        self._installer.finished.connect(self._on_install_finished)
        server.started.connect(self._on_started)
        server.stopped.connect(self._on_stopped)

        self._folder_edit = QLineEdit(str(folder))
        choose = QPushButton("Choisir…")
        choose.clicked.connect(self._choose_folder)
        row = QHBoxLayout()
        row.addWidget(QLabel("Dossier de travail"))
        row.addWidget(self._folder_edit, 1)
        row.addWidget(choose)

        self._toggle_button = QPushButton(_START_LABEL)
        self._toggle_button.clicked.connect(self._toggle)
        self._install_button = QPushButton("Installation")
        self._install_button.clicked.connect(self._install)
        buttons = QHBoxLayout()
        buttons.addWidget(self._toggle_button)
        buttons.addWidget(self._install_button)
        buttons.addStretch(1)

        self._status = QLabel()
        self._status.setObjectName("status")
        self._status.setWordWrap(True)
        self._status.setTextInteractionFlags(
            self._status.textInteractionFlags().TextSelectableByMouse
        )

        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addLayout(buttons)
        layout.addWidget(self._status)
        layout.addStretch(1)
        self._refresh()

    def _refresh(self) -> None:
        if self._server.is_running():
            self._toggle_button.setText(_STOP_LABEL)
        else:
            self._toggle_button.setText(_START_LABEL)
            self._status.setText("Serveur arrêté.")

    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Dossier de travail", self._folder_edit.text()
        )
        if chosen:
            self._folder_edit.setText(chosen)

    def _toggle(self) -> None:
        if self._server.is_running():
            self._server.stop()
            return
        if not self._server.is_installed():
            self._status.setText("Jupyter n'est pas installé : cliquez sur Installation.")
            return
        self._status.setText("Démarrage du serveur…")
        if self._server.start(Path(self._folder_edit.text())):
            self._toggle_button.setText(_STOP_LABEL)
        else:
            self._status.setText("Impossible de démarrer le serveur Jupyter.")

    def _on_started(self, url: str) -> None:
        self._toggle_button.setText(_STOP_LABEL)
        self._status.setText(f"Serveur démarré : {url}")
        QDesktopServices.openUrl(QUrl(url))

    def _on_stopped(self) -> None:
        self._refresh()

    def _install(self) -> None:
        if self._installer.is_running():
            return
        self._install_button.setEnabled(False)
        self._status.setText("Installation de notebook en cours…")
        self._installer.install(["notebook"])

    def _on_install_finished(self, ok: bool) -> None:
        self._install_button.setEnabled(True)
        self._status.setText(
            "Jupyter est installé." if ok else "L'installation de Jupyter a échoué."
        )
