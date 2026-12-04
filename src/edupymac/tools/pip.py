"""Installing Python modules with pip (or uv when pip is missing)."""

from __future__ import annotations

import codecs
import shutil

from PyQt6.QtCore import QObject, QProcess, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

_NO_PIP_MARKER = "No module named pip"


def _utf8_decoder() -> codecs.IncrementalDecoder:
    return codecs.getincrementaldecoder("utf-8")("replace")


class PipInstaller(QObject):
    """Run ``python -m pip install`` asynchronously and stream its output."""

    output = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def __init__(self, python: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._python = python
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._on_ready_read)
        self._process.finished.connect(self._on_process_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._running = False
        self._cancelled = False
        self._tried_uv = False
        self._log = ""
        self._pip_args: list[str] = []
        self._decoder = _utf8_decoder()

    def install(self, names: list[str], proxy: str | None = None, upgrade: bool = False) -> None:
        """Install ``names``. Does nothing if an installation is already running."""
        if self._running:
            return
        self._running = True
        self._cancelled = False
        self._tried_uv = False
        self._log = ""
        self._pip_args = [*names]
        if proxy:
            self._pip_args += ["--proxy", proxy]
        if upgrade:
            self._pip_args.append("--upgrade")
        self._decoder = _utf8_decoder()
        self._process.start(self._python, ["-m", "pip", "install", *self._pip_args])

    def is_running(self) -> bool:
        """Whether an installation is in progress."""
        return self._running

    def cancel(self) -> None:
        """Stop the installation; ``finished(False)`` follows."""
        if not self._running:
            return
        self._cancelled = True
        # ``finished`` (or ``errorOccurred`` for a start that fails) reports the cancel. Finishing
        # here too emitted ``finished`` twice when cancel() ran from an ``output`` slot.
        self._process.kill()

    def _emit(self, text: str) -> None:
        self._log += text
        self.output.emit(text)

    def _on_ready_read(self, final: bool = False) -> None:
        # Incremental: a multi-byte character may be cut across two reads.
        text = self._decoder.decode(bytes(self._process.readAllStandardOutput()), final)
        if text:
            self._emit(text)

    def _on_process_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        if not self._running:
            return
        self._on_ready_read(final=True)
        if self._cancelled:
            self._emit("\nInstallation annulée.\n")
            self._finish(False)
        elif exit_code == 0:
            self._finish(True)
        elif _NO_PIP_MARKER in self._log and not self._tried_uv:
            self._fall_back_to_uv()
        else:
            self._finish(False)

    def _fall_back_to_uv(self) -> None:
        self._tried_uv = True
        uv = shutil.which("uv")
        if uv is None:
            self._emit(
                "\nErreur : pip est introuvable pour cet interpréteur Python "
                "et uv n'est pas installé.\n"
            )
            self._finish(False)
            return
        self._emit("\npip n'est pas disponible : installation avec uv.\n")
        self._decoder = _utf8_decoder()
        self._process.start(uv, ["pip", "install", "--python", self._python, *self._pip_args])

    def _on_error(self, error: QProcess.ProcessError) -> None:
        # A process that never started emits no `finished` signal.
        if error == QProcess.ProcessError.FailedToStart and self._running:
            self._emit(f"Erreur : impossible de lancer {self._process.program()}.\n")
            self._finish(False)

    def _finish(self, ok: bool) -> None:
        self._running = False
        self.finished.emit(ok)


class InstallModuleDialog(QDialog):
    """« Installation d'un nouveau module »: pip install with an optional proxy."""

    output = pyqtSignal(str)

    def __init__(self, python: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Installation d'un nouveau module")
        self.resize(560, 380)
        self._installer = PipInstaller(python, self)
        self._installer.output.connect(self._on_output)
        self._installer.finished.connect(self._on_finished)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("ex. : numpy pandas")
        self._proxy_edit = QLineEdit()
        form = QFormLayout()
        form.addRow("Nom du module", self._name_edit)
        form.addRow("Proxy (facultatif)", self._proxy_edit)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)

        self._install_button = QPushButton("Installer")
        self._install_button.setDefault(True)
        self._install_button.clicked.connect(self._install)
        self._close_button = QPushButton("Fermer")
        self._close_button.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self._install_button)
        buttons.addWidget(self._close_button)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._log, 1)
        layout.addLayout(buttons)

    def _install(self) -> None:
        names = self._name_edit.text().split()
        if not names or self._installer.is_running():
            return
        proxy = self._proxy_edit.text().strip() or None
        self._install_button.setEnabled(False)
        self._installer.install(names, proxy=proxy)

    def _on_output(self, text: str) -> None:
        self._log.moveCursor(self._log.textCursor().MoveOperation.End)
        self._log.insertPlainText(text)
        self.output.emit(text)

    def _on_finished(self, ok: bool) -> None:
        self._install_button.setEnabled(True)
        message = "\nInstallation terminée.\n" if ok else "\nL'installation a échoué.\n"
        self._on_output(message)

    def done(self, result: int) -> None:  # noqa: D102 - Qt override
        self._installer.cancel()
        super().done(result)
