"""The ``bdb`` debugger used by the runner. Standard library only (no Qt, no edupymac imports).

``StudentBdb`` traces the student's files only: it never stops in the runner, the standard
library or site-packages. Whenever it must pause it calls ``on_pause(frame)``, which blocks the
main thread until the IDE sends the next command, and returns that command (a dict).
"""

from __future__ import annotations

import bdb
import linecache
import os
import sys
import threading
from collections.abc import Callable


class DebugQuit(BaseException):
    """Raised inside the student's code to end a debug run on ``debug_quit``."""


class StudentBdb(bdb.Bdb):
    """A ``bdb.Bdb`` restricted to the student's own files."""

    def __init__(
        self,
        is_student: Callable[[str], bool],
        on_pause: Callable[[object], dict],
    ) -> None:
        super().__init__()
        self._is_student = is_student
        self._on_pause = on_pause
        self._lock = threading.Lock()
        self._canonic_cache: dict[str, str] = {}

    # ------------------------------------------------------------------ bdb hooks
    def canonic(self, filename: str) -> str:
        """Breakpoints are matched on ``os.path.realpath``."""
        if filename.startswith("<") and filename.endswith(">"):
            return filename
        cached = self._canonic_cache.get(filename)
        if cached is None:
            cached = self._canonic_cache[filename] = os.path.realpath(filename)
        return cached

    def stop_here(self, frame) -> bool:
        if not self._is_student(frame.f_code.co_filename):
            return False
        return super().stop_here(frame)

    def break_anywhere(self, frame) -> bool:
        # Trace every student frame, so a breakpoint added later still hits in a running one.
        return self._is_student(frame.f_code.co_filename)

    def user_line(self, frame) -> None:
        self._apply(self._on_pause(frame), frame)

    # ------------------------------------------------------------------ breakpoints
    def set_file_breakpoints(self, path: str, lines: list[int]) -> None:
        """Replace the breakpoints of one file. Safe to call from another thread."""
        with self._lock:
            linecache.checkcache(path)
            self.clear_all_file_breaks(path)
            for line in lines:
                self.set_break(path, int(line))  # an invalid line is ignored

    # ------------------------------------------------------------------ running
    def run_student(self, code, namespace: dict, breakpoints: dict[str, list[int]]) -> None:
        """Run ``code`` under the debugger. Returns or raises what the code does."""
        self.reset()
        self.clear_all_breaks()
        for path, lines in breakpoints.items():
            self.set_file_breakpoints(path, lines)
        # Continue mode: stop only on breakpoints. The calling frame is never traced, so
        # it works as a stop frame that is never reached.
        self._set_stopinfo(sys._getframe(), None, -1)
        sys.settrace(self.trace_dispatch)
        try:
            exec(code, namespace)
        finally:
            sys.settrace(None)

    def _continue(self) -> None:
        self._set_stopinfo(self.botframe, None, -1)

    def _student_ancestor(self, frame):
        caller = frame.f_back
        while caller is not None and not self._is_student(caller.f_code.co_filename):
            caller = caller.f_back
        return caller

    def _apply(self, msg: dict, frame) -> None:
        """Set the stepping mode requested by the IDE, or quit."""
        cmd = msg.get("cmd")
        if cmd == "step":
            mode = msg.get("mode")
            if mode == "into":
                self.set_step()
            elif mode == "over":
                self.set_next(frame)
            elif mode == "out":
                caller = self._student_ancestor(frame)
                if caller is None:
                    self._continue()
                else:
                    self._set_stopinfo(caller, None)
            else:
                self._continue()
        elif cmd == "run_to":
            self.set_break(msg["path"], int(msg["line"]), temporary=True)
            self._continue()
        else:  # debug_quit
            sys.settrace(None)
            raise DebugQuit
