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
import linecache
import os
import queue
import reprlib
import socket
import sys
import threading
import traceback
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
# Compared with realpath'd frame files: /tmp, a DMG volume or a home folder may be symlinks.
_HERE_REAL = os.path.realpath(_HERE)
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


def _load_sibling(name: str):
    """Load a sibling module by path, so no package import is needed."""
    spec = importlib.util.spec_from_file_location(
        f"_edupymac_{name}", os.path.join(_HERE, f"{name}.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_protocol():
    return _load_sibling("protocol")


def _under(path: str, roots: tuple[str, ...]) -> bool:
    return any(path == root or path.startswith(root.rstrip(os.sep) + os.sep) for root in roots)


def _is_own_file(filename: str) -> bool:
    """True for the runner's own files (runner.py, debugger.py, protocol.py)."""
    return _under(os.path.realpath(filename), (_HERE_REAL,))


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
        self._main_file: str | None = None  # file name of the last run, maybe "<module1>"
        self._baseline_modules = set(sys.modules)
        self._library_roots = tuple(
            os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix}
        )
        self._student_cache: dict[str, bool] = {}
        self._watches: list[str] = []
        self._paused = threading.Event()  # set while the main thread waits in a pause
        self._pause_frame = None  # the frame the user is looking at while paused
        self._pause_line = 0
        self._pause_exception: dict | None = None
        self._debugger = _load_sibling("debugger")
        self._bdb = self._debugger.StudentBdb(self._is_student_file, self._debug_pause)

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
                self._route(msg)

    def _route(self, msg: dict) -> None:
        """Queue a command. A few are handled right away: they must work while code runs."""
        cmd = msg.get("cmd")
        if cmd == "input_reply":
            self._replies.put(msg)
        elif cmd == "set_breakpoints":
            self._bdb.set_file_breakpoints(msg["path"], msg.get("lines", []))
        elif cmd == "set_watches":
            self._watches = [str(e) for e in msg.get("expressions", [])]
            if self._paused.is_set():
                self._commands.put(msg)  # the main thread re-sends the pause state
        else:
            self._commands.put(msg)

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
        self.send({"ev": "ready", "version": sys.version, "platform": sys.platform})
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
            self._run_file(msg["path"], msg.get("source"))
        elif cmd == "exec":
            self._exec(msg.get("code", ""))
        elif cmd == "debug":
            self._pending.clear()
            self._debug_file(msg["path"], msg.get("breakpoints", {}), msg.get("source"))

    # ------------------------------------------------------------------ run
    def _run_file(self, path: str, source: str | None = None) -> None:
        ok = True
        try:
            code = self._prepare(path, source)
            exec(code, self._namespace)
        except BaseException as exc:  # noqa: BLE001 - everything user code raises
            ok = self._report(exc)
        self._finish(ok)

    def _prepare(self, path: str, source: str | None = None):
        """Set up a fresh ``__main__`` for ``path`` and return its compiled code.

        ``source`` is the editor's text, run instead of the file on disk; ``path`` is then
        ``"<module1>"`` for an untitled document, run from the home folder.
        """
        self._reload_user_modules()
        # With -P nothing of ours is on sys.path[0]: replace only the previous run's folder.
        if self._user_dir in sys.path:
            sys.path.remove(self._user_dir)
        self._user_dir = None
        if path.startswith("<"):
            os.chdir(os.path.expanduser("~"))
        else:
            folder = os.path.dirname(os.path.abspath(path))
            os.chdir(folder)
            sys.path.insert(0, folder)
            self._user_dir = folder
        self._main_file = path
        sys.argv = [path]
        self._namespace = {"__name__": "__main__", "__file__": path}
        if source is None:
            linecache.cache.pop(path, None)  # forget the text of an earlier unsaved run
            with open(path, "rb") as handle:
                source = handle.read()
        else:
            # Tracebacks and breakpoints read the lines from here, not from the disk.
            linecache.cache[path] = (len(source), None, source.splitlines(True), path)
        return compile(source, path, "exec")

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
            frame = self._pause_frame
            if frame is None:
                exec(compiled, self._namespace)
            else:
                # Paused: run in the frame being looked at. Tracing is off here: suspended inside
                # the trace callback, or already cleared at an exception pause.
                exec(compiled, frame.f_globals, frame.f_locals)
        except BaseException as exc:  # noqa: BLE001
            self._pending.clear()
            ok = self._report(exc)
        if self._pause_frame is not None:
            self._flush_streams()
            self._send_paused()  # still paused: refresh the variables instead of ``done``
            return
        self._finish(ok)

    # ------------------------------------------------------------------ debugger
    def _is_student_file(self, filename: str) -> bool:
        """True for the student's own files: not the runner, the stdlib or site-packages."""
        if filename == self._main_file:  # also an untitled "<module1>"
            return True
        known = self._student_cache.get(filename)
        if known is None:
            known = bool(filename) and not filename.startswith("<")
            if known:
                real = os.path.realpath(filename)
                known = not _under(real, self._library_roots) and not _is_own_file(filename)
            self._student_cache[filename] = known
        return known

    def _debug_file(self, path: str, breakpoints: dict, source: str | None = None) -> None:
        ok = True
        try:
            code = self._prepare(path, source)
            self._bdb.run_student(code, self._namespace, breakpoints)
        except self._debugger.DebugQuit:
            ok = False
        except BaseException as exc:  # noqa: BLE001
            ok = self._debug_error(exc)
        self._finish(ok)

    def _debug_error(self, exc: BaseException) -> bool:
        """An error ended the debug run: stop on its line first, then report it as usual."""
        if not isinstance(exc, (SystemExit, KeyboardInterrupt)):
            entries = [
                (tb.tb_frame, tb.tb_lineno)
                for tb in _walk_tb(exc.__traceback__)
                if self._is_student_file(tb.tb_frame.f_code.co_filename)
            ]
            if entries:
                frame, line = entries[-1]
                info = {"type": type(exc).__name__, "message": str(exc)}
                msg = self._debug_pause(frame, line, info)
                if msg.get("cmd") == "debug_quit":
                    return False
        return self._report(exc)

    def _debug_pause(self, frame, line: int | None = None, exception: dict | None = None) -> dict:
        """Tell the IDE we are paused and wait for the command that resumes the run."""
        self._pause_frame = frame
        self._pause_line = line if line is not None else frame.f_lineno
        self._pause_exception = exception
        self._flush_streams()
        self._send_paused()
        self._paused.set()
        try:
            while True:
                try:
                    msg = self._commands.get()
                except KeyboardInterrupt:
                    return {"cmd": "debug_quit"}
                cmd = msg.get("cmd")
                if cmd == "exec":
                    self._exec(msg.get("code", ""))
                elif cmd == "set_watches":
                    self._send_paused()
                elif cmd in ("step", "run_to", "debug_quit"):
                    return msg
        finally:
            self._paused.clear()
            self._pause_frame = None
            self._pause_exception = None

    def _send_paused(self) -> None:
        frame = self._pause_frame
        frames = []
        walker = frame
        while walker is not None:
            name = walker.f_code.co_filename
            if self._is_student_file(name):
                frames.append(
                    {"file": name, "line": walker.f_lineno, "function": walker.f_code.co_name}
                )
            walker = walker.f_back
        frames.reverse()
        frames[-1]["line"] = self._pause_line
        self.send(
            {
                "ev": "paused",
                "file": frame.f_code.co_filename,
                "line": self._pause_line,
                "frames": frames,
                "locals": self._format_namespace(frame.f_locals),
                "globals": self._format_namespace(frame.f_globals),
                "watches": [self._watch(expr, frame) for expr in self._watches],
                "exception": self._pause_exception,
            }
        )

    @staticmethod
    def _watch(expr: str, frame) -> dict:
        try:
            text = _REPR.repr(eval(expr, frame.f_globals, frame.f_locals))[:_MAX_REPR]
        except BaseException as exc:  # noqa: BLE001
            text = f"<erreur: {type(exc).__name__}>"
        return {"expr": expr, "repr": text}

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
        return self._format_namespace(self._namespace)

    @staticmethod
    def _format_namespace(namespace: dict) -> list[dict]:
        items = []
        for name, value in list(namespace.items()):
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
            if not _is_own_file(f.filename)  # runner.py, and debugger.py in a debug run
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


def _walk_tb(tb):
    while tb is not None:
        yield tb
        tb = tb.tb_next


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
