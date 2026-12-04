"""IDE side of the backend: starts the runner process and talks to it over a Unix socket."""

from __future__ import annotations

import codecs
import os
import shutil
import signal
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from .protocol import decode_lines, encode

_RUNNER = Path(__file__).with_name("runner.py")
_STOP_GRACE_MS = 2000  # time the runner gets to answer SIGINT before it is killed


def student_python(executable: str | None = None) -> str:
    """The interpreter for students' programs.

    In the packaged app it is the standalone Python bundled in
    ``Contents/Resources/student-python`` (it has tkinter, lycee, numpy, matplotlib).
    Elsewhere (development), the interpreter running edupymac.
    """
    executable = executable or sys.executable
    bundled = Path(executable).resolve().parents[1] / "Resources/student-python/bin/python3"
    return str(bundled) if bundled.exists() else executable


class PythonClient(QObject):
    """Runs student code in a separate Python process (the "runner").

    ``state`` is one of ``"inactive"``, ``"ready"``, ``"busy"``, ``"paused"`` (a debug run
    waits at a line) and ``"error"``.
    A console line that is an incomplete statement emits ``needs_more`` and leaves the
    client ``"ready"``, so the next line can be sent with ``run_code``.
    """

    output = pyqtSignal(str, str)  # text, stream ("stdout" | "stderr")
    input_requested = pyqtSignal(str)  # prompt
    needs_more = pyqtSignal()
    exception_raised = pyqtSignal(dict)
    variables_changed = pyqtSignal(list)
    finished = pyqtSignal(bool)  # ok
    state_changed = pyqtSignal(str)
    restarted = pyqtSignal()
    paused = pyqtSignal(dict)  # the ``paused`` event of a debug run

    def __init__(self, python: str | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._python = python or student_python()
        self._state = "inactive"
        self.python_version = ""  # filled in by the runner's "ready" message
        self.python_platform = ""
        self._process: QProcess | None = None
        self._server: QLocalServer | None = None
        self._socket: QLocalSocket | None = None
        self._sock_dir: str | None = None
        self._buffer = b""
        self._decoders: dict[str, codecs.IncrementalDecoder] = {}
        self._watches: list[str] = []
        self._stop_timer = QTimer(self)
        self._stop_timer.setSingleShot(True)
        self._stop_timer.setInterval(_STOP_GRACE_MS)
        self._stop_timer.timeout.connect(self._on_stop_timeout)

    # ------------------------------------------------------------------ public API
    @property
    def state(self) -> str:
        """Current engine state."""
        return self._state

    def is_busy(self) -> bool:
        """True while a run or console statement is executing."""
        return self._state == "busy"

    def start(self) -> None:
        """Start the runner. ``state_changed("ready")`` is emitted once it is up."""
        if self._process is None:
            self._launch()

    def restart(self) -> None:
        """Kill the runner and start a fresh one (new namespace)."""
        self._teardown()
        self._set_state("inactive")
        self._launch()

    def shutdown(self) -> None:
        """Stop the runner for good. Safe to call more than once."""
        self._teardown()
        self._set_state("inactive")

    def run_file(self, path: str, source: str | None = None) -> None:
        """Run a file in a fresh ``__main__``. Ignored unless the client is ready.

        With ``source``, run that text instead of the file on disk. ``path`` may then be
        ``"<title>"`` for an untitled document.
        """
        self._send_command({"cmd": "run", "path": str(path), "source": source})

    def run_code(self, code: str) -> None:
        """Run a console line or a selection in the current namespace.

        Ignored unless ready or paused (then it runs in the paused frame).
        """
        if self._state == "paused" and self._socket is not None:
            self._write({"cmd": "exec", "code": code})
        else:
            self._send_command({"cmd": "exec", "code": code})

    def debug_file(
        self, path: str, breakpoints: dict[str, set[int]], source: str | None = None
    ) -> None:
        """Run a file under the debugger (``source`` as in ``run_file``). Ignored unless ready."""
        if self._state != "ready" or self._socket is None:
            return
        self._write({"cmd": "set_watches", "expressions": list(self._watches)})
        lines = {str(file): sorted(int(n) for n in nums) for file, nums in breakpoints.items()}
        self._send_command(
            {"cmd": "debug", "path": str(path), "breakpoints": lines, "source": source}
        )

    def set_breakpoints(self, path: str, lines: set[int]) -> None:
        """Replace the breakpoints of one file. Allowed any time the process is up."""
        self._write({"cmd": "set_breakpoints", "path": str(path), "lines": sorted(lines)})

    def step_into(self) -> None:
        """Debugger: run to the next line, entering student functions."""
        self._resume_with({"cmd": "step", "mode": "into"})

    def step_over(self) -> None:
        """Debugger: run to the next line of the current function."""
        self._resume_with({"cmd": "step", "mode": "over"})

    def step_out(self) -> None:
        """Debugger: run until the current function returns."""
        self._resume_with({"cmd": "step", "mode": "out"})

    def resume(self) -> None:
        """Debugger: run to the next breakpoint or the end."""
        self._resume_with({"cmd": "step", "mode": "continue"})

    def run_to(self, path: str, line: int) -> None:
        """Debugger: run until ``line`` (1-based) of ``path``."""
        self._resume_with({"cmd": "run_to", "path": str(path), "line": int(line)})

    def set_watches(self, expressions: list[str]) -> None:
        """Remember the watched expressions; the runner evaluates them at every pause."""
        self._watches = list(expressions)
        self._write({"cmd": "set_watches", "expressions": self._watches})

    def send_input(self, value: str | None) -> None:
        """Answer an ``input_requested``. ``None`` means the user cancelled."""
        self._write({"cmd": "input_reply", "value": value})

    def stop(self) -> None:
        """Interrupt the running code (SIGINT); kill and restart if it does not react."""
        if self._process is None:
            return
        if self._state == "paused":
            self._write({"cmd": "debug_quit"})
            self._stop_timer.start()
            return
        if not self.is_busy():
            return
        pid = self._process.processId()
        if pid:
            try:
                os.kill(pid, signal.SIGINT)
            except OSError:
                pass
        self._stop_timer.start()

    # ------------------------------------------------------------------ lifecycle
    def _launch(self) -> None:
        self._buffer = b""
        self._decoders = {
            "stdout": codecs.getincrementaldecoder("utf-8")("replace"),
            "stderr": codecs.getincrementaldecoder("utf-8")("replace"),
        }
        # AF_UNIX paths are limited to 104 bytes on macOS; $TMPDIR can be longer than that.
        self._sock_dir = tempfile.mkdtemp(prefix="edupy-", dir="/tmp")
        sock_path = os.path.join(self._sock_dir, "r.sock")

        server = QLocalServer(self)
        server.newConnection.connect(lambda s=server: self._on_new_connection(s))
        if not server.listen(sock_path):
            self._teardown()
            self._set_state("error")
            return
        self._server = server

        process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        process.setProcessEnvironment(env)
        process.readyReadStandardOutput.connect(
            lambda p=process: self._on_process_output(p, "stdout")
        )
        process.readyReadStandardError.connect(
            lambda p=process: self._on_process_output(p, "stderr")
        )
        process.finished.connect(lambda _code, _status, p=process: self._on_process_ended(p))
        process.errorOccurred.connect(lambda err, p=process: self._on_process_error(p, err))
        self._process = process
        process.start(self._python, ["-u", "-P", str(_RUNNER), sock_path])

    def _teardown(self) -> None:
        """Release the process, socket and temp dir. Late signals from them are ignored."""
        self._stop_timer.stop()
        process, self._process = self._process, None
        socket_, self._socket = self._socket, None
        server, self._server = self._server, None
        if socket_ is not None:
            socket_.abort()
            socket_.deleteLater()
        if server is not None:
            server.close()
            server.deleteLater()
        if process is not None:
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(2000)
            process.deleteLater()
        if self._sock_dir is not None:
            shutil.rmtree(self._sock_dir, ignore_errors=True)
            self._sock_dir = None
        self._buffer = b""

    def _set_state(self, state: str) -> None:
        if state != self._state:
            self._state = state
            self.state_changed.emit(state)

    # ------------------------------------------------------------------ sending
    def _send_command(self, msg: dict) -> None:
        if self._state != "ready" or self._socket is None:
            return
        self._set_state("busy")
        self._write(msg)

    def _resume_with(self, msg: dict) -> None:
        if self._state != "paused" or self._socket is None:
            return
        self._set_state("busy")
        self._write(msg)

    def _write(self, msg: dict) -> None:
        if self._socket is not None:
            self._socket.write(encode(msg))
            self._socket.flush()

    # ------------------------------------------------------------------ receiving
    def _on_new_connection(self, server: QLocalServer) -> None:
        if server is not self._server or self._socket is not None:
            return
        socket_ = server.nextPendingConnection()
        if socket_ is None:
            return
        self._socket = socket_
        socket_.readyRead.connect(lambda s=socket_: self._on_ready_read(s))
        server.close()  # one runner per server; also removes the socket file

    def _on_ready_read(self, socket_: QLocalSocket) -> None:
        if socket_ is not self._socket:
            return
        try:
            messages, self._buffer = decode_lines(self._buffer + bytes(socket_.readAll().data()))
        except ValueError:
            self._buffer = b""
            return
        for msg in messages:
            if socket_ is not self._socket:
                return  # a handler tore the connection down
            self._dispatch(msg)

    def _dispatch(self, msg: dict) -> None:
        ev = msg.get("ev")
        if ev == "ready":
            # The interpreter's sys.version and sys.platform, for the console banner.
            self.python_version = msg.get("version", "")
            self.python_platform = msg.get("platform", "")
            self._set_state("ready")
        elif ev == "output":
            self.output.emit(msg["text"], msg["stream"])
        elif ev == "input_request":
            self.input_requested.emit(msg["prompt"])
        elif ev == "paused":
            self._set_state("paused")
            self.paused.emit(msg)
        elif ev == "more":
            if self._state != "paused":
                self._set_state("ready")
            self.needs_more.emit()
        elif ev == "exception":
            self.exception_raised.emit(msg)
        elif ev == "variables":
            self.variables_changed.emit(msg["items"])
        elif ev == "done":
            self._stop_timer.stop()
            self._set_state("ready")
            self.finished.emit(bool(msg["ok"]))

    def _on_process_output(self, process: QProcess, stream: str) -> None:
        if process is not self._process:
            return
        if stream == "stdout":
            raw = process.readAllStandardOutput()
        else:
            raw = process.readAllStandardError()
        text = self._decoders[stream].decode(bytes(raw.data()))
        if text:
            self.output.emit(text, stream)

    # ------------------------------------------------------------------ failures
    def _on_process_ended(self, process: QProcess) -> None:
        if process is not self._process:
            return
        self._stop_timer.stop()
        was_busy = self._state in ("busy", "paused")
        self._fail()
        if was_busy:
            self.finished.emit(False)

    def _on_process_error(self, process: QProcess, error: QProcess.ProcessError) -> None:
        if process is self._process and error == QProcess.ProcessError.FailedToStart:
            self._fail()

    def _fail(self) -> None:
        """The runner is gone without being asked to: drop it and report ``error``."""
        self._teardown()
        self._set_state("error")

    def _on_stop_timeout(self) -> None:
        """The runner ignored SIGINT: kill it and start a new one."""
        self.restart()
        self.restarted.emit()
