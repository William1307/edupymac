"""The process that runs student code. Standard library only: no Qt, no edupymac imports.

Started by the IDE as ``python -u -P runner.py <socket path>`` (``-P`` keeps this folder off
``sys.path``). User code runs on the **main thread** (tkinter, turtle and matplotlib need it
on macOS); a reader thread receives commands from the IDE socket and queues them.
"""

from __future__ import annotations

import builtins
import codeop
import importlib.util
import io
import os
import queue
import reprlib
import socket
import sys
import threading
import traceback
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
_RUNNER_FILE = os.path.abspath(__file__)
_MAX_REPR = 200
_REPR_FAILED = "<repr() a échoué>"


class _BoundedRepr(reprlib.Repr):
    """``reprlib.Repr`` that never walks a whole huge container, and reports failing reprs."""

    def __init__(self) -> None:
        super().__init__()
        self.maxlevel = 3
        self.maxlist = self.maxtuple = self.maxset = self.maxfrozenset = 30
        self.maxdict = self.maxdeque = self.maxarray = 30
        self.maxstring = self.maxother = _MAX_REPR

    def repr_instance(self, x: object, level: int) -> str:
        try:
            text = repr(x)
        except Exception:  # noqa: BLE001
            return _REPR_FAILED
        if len(text) <= self.maxother:
            return text
        keep = max((self.maxother - 3) // 2, 0)
        return text[:keep] + "..." + text[len(text) - keep :]


_REPR = _BoundedRepr()


def _load_protocol():
    """Load the sibling protocol.py by path, so no package import is needed."""
    spec = importlib.util.spec_from_file_location(
        "_edupymac_protocol", os.path.join(_HERE, "protocol.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Runner:
    """Executes commands from the IDE in a persistent ``__main__`` namespace."""

    def __init__(self, sock: socket.socket) -> None:
        self._protocol = _load_protocol()
        self._sock = sock
        self._send_lock = threading.Lock()
        self._commands: queue.Queue = queue.Queue()
        self._replies: queue.Queue = queue.Queue()
        self._namespace: dict = {"__name__": "__main__"}
        self._pending: list[str] = []  # lines of an incomplete console statement
        self._user_dir: str | None = None  # folder of the last run file, first on sys.path
        self._baseline_modules = set(sys.modules)
        self._library_roots = tuple(
            os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix}
        )

    # ------------------------------------------------------------------ transport
    def send(self, msg: dict) -> None:
        data = self._protocol.encode(msg)
        with self._send_lock:
            try:
                self._sock.sendall(data)
            except OSError:
                pass  # the IDE is gone; the reader thread will end the process

    def _read_loop(self) -> None:
        buffer = b""
        while True:
            try:
                chunk = self._sock.recv(65536)
            except OSError:
                chunk = b""
            if not chunk:
                os._exit(0)  # the IDE closed the connection: never linger as an orphan
            messages, buffer = self._protocol.decode_lines(buffer + chunk)
            for msg in messages:
                target = self._replies if msg.get("cmd") == "input_reply" else self._commands
                target.put(msg)

    # ------------------------------------------------------------------ streams
    def _install_io(self) -> None:
        sys.stdout = _Stream(self, "stdout")
        sys.stderr = _Stream(self, "stderr")
        builtins.input = self._input

    def _input(self, prompt: object = "") -> str:
        self.send({"ev": "input_request", "prompt": str(prompt)})
        reply = self._replies.get()
        value = reply.get("value")
        if value is None:
            raise KeyboardInterrupt
        return value

    # ------------------------------------------------------------------ main loop
    def serve(self) -> None:
        os.environ.setdefault("MPLBACKEND", "macosx")
        # No __pycache__ in the student's folder, and no stale .pyc after a quick edit.
        sys.dont_write_bytecode = True
        self._install_io()
        threading.Thread(target=self._read_loop, daemon=True).start()
        self.send({"ev": "ready"})
        while True:
            try:
                msg = self._commands.get()
                self._handle(msg)
            except KeyboardInterrupt:
                # SIGINT while idle: nothing is running, so ignore it.
                continue

    def _handle(self, msg: dict) -> None:
        cmd = msg.get("cmd")
        if cmd == "run":
            self._pending.clear()
            self._run_file(msg["path"])
        elif cmd == "exec":
            self._exec(msg.get("code", ""))

    # ------------------------------------------------------------------ run
    def _run_file(self, path: str) -> None:
        ok = True
        try:
            self._reload_user_modules()
            folder = os.path.dirname(os.path.abspath(path))
            os.chdir(folder)
            # With -P nothing of ours is on sys.path[0]: replace only the previous run's folder.
            if self._user_dir in sys.path:
                sys.path.remove(self._user_dir)
            sys.path.insert(0, folder)
            self._user_dir = folder
            sys.argv = [path]
            self._namespace = {"__name__": "__main__", "__file__": path}
            with open(path, "rb") as handle:
                source = handle.read()
            code = compile(source, path, "exec")
            exec(code, self._namespace)
        except BaseException as exc:  # noqa: BLE001 - everything user code raises
            ok = self._report(exc)
        self._finish(ok)

    def _reload_user_modules(self) -> None:
        """Forget modules the student imported, so edited files are read again."""
        for name in set(sys.modules) - self._baseline_modules:
            file = getattr(sys.modules[name], "__file__", None)
            if file and not os.path.realpath(file).startswith(self._library_roots):
                del sys.modules[name]

    # ------------------------------------------------------------------ console
    def _exec(self, code: str) -> None:
        ok = True
        try:
            if not self._pending and "\n" in code.strip("\n"):
                compiled = compile(code + "\n", "<console>", "exec")
            else:
                self._pending.append(code)
                compiled = codeop.compile_command("\n".join(self._pending), "<console>", "single")
                if compiled is None:
                    self.send({"ev": "more"})
                    return
                self._pending.clear()
            exec(compiled, self._namespace)
        except BaseException as exc:  # noqa: BLE001
            self._pending.clear()
            ok = self._report(exc)
        self._finish(ok)

    # ------------------------------------------------------------------ results
    def _finish(self, ok: bool) -> None:
        self._flush_streams()
        self.send({"ev": "variables", "items": self._variables()})
        self.send({"ev": "done", "ok": ok})

    def _flush_streams(self) -> None:
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.flush()
            except Exception:  # noqa: BLE001
                pass

    def _variables(self) -> list[dict]:
        items = []
        for name, value in list(self._namespace.items()):
            if name.startswith("__") and name.endswith("__"):
                continue
            if isinstance(value, types.ModuleType):
                continue
            try:
                text = _REPR.repr(value)
            except Exception:  # noqa: BLE001
                text = _REPR_FAILED
            items.append({"name": name, "type": type(value).__name__, "repr": text[:_MAX_REPR]})
        return items

    def _report(self, exc: BaseException) -> bool:
        """Report a raised exception to the IDE. Returns the ``ok`` flag for ``done``."""
        if isinstance(exc, SystemExit):
            if exc.code is None or exc.code == 0:
                return True
            if not isinstance(exc.code, int):
                sys.stderr.write(f"{exc.code}\n")
            return False
        if isinstance(exc, KeyboardInterrupt):
            sys.stderr.write("KeyboardInterrupt\n")
            return False
        frames = [
            f
            for f in traceback.extract_tb(exc.__traceback__)
            if os.path.abspath(f.filename) != _RUNNER_FILE
        ]
        listing = [{"file": f.filename, "line": f.lineno or 0, "function": f.name} for f in frames]
        if isinstance(exc, SyntaxError) and exc.lineno:
            listing.append(
                {"file": exc.filename or "<console>", "line": exc.lineno, "function": "<module>"}
            )
        text = ""
        if frames:
            text = "Traceback (most recent call last):\n" + "".join(traceback.format_list(frames))
        text += "".join(traceback.format_exception_only(type(exc), exc))
        self.send(
            {
                "ev": "exception",
                "type": type(exc).__name__,
                "message": str(exc),
                "text": text,
                "frames": listing,
            }
        )
        return False


class _Stream(io.TextIOBase):
    """A text stream that forwards everything written to it as ``output`` events."""

    def __init__(self, runner: Runner, name: str) -> None:
        self._runner = runner
        self._name = name

    @property
    def encoding(self) -> str:
        return "utf-8"

    def writable(self) -> bool:
        return True

    def isatty(self) -> bool:
        return False

    def write(self, text: str) -> int:
        if text:
            self._runner.send({"ev": "output", "stream": self._name, "text": text})
        return len(text)

    def flush(self) -> None:
        pass


def main(argv: list[str]) -> None:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.connect(argv[1])
    Runner(sock).serve()


if __name__ == "__main__":
    main(sys.argv)
