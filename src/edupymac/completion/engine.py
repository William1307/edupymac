"""jedi-backed completion and calltips, plus a worker thread to keep the UI responsive."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import jedi
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot


@dataclass(frozen=True)
class Completion:
    """One completion candidate."""

    name: str
    complete: str
    type: str
    signature: str = ""
    docstring: str = ""


def _safe(call, default):
    try:
        return call()
    except Exception:
        return default


def complete(
    source: str,
    line: int,
    column: int,
    path: str | None = None,
    extra_names: Sequence[tuple[str, str]] = (),
) -> list[Completion]:
    """Return completions at ``line`` (1-based), ``column`` (0-based). Never raises."""
    try:
        script = jedi.Script(source, path=path)
        raw = script.complete(line, column)
        items: list[Completion] = []
        for c in raw:
            items.append(
                Completion(
                    name=c.name,
                    complete=c.complete or "",
                    type=c.type,
                    signature=_safe(lambda c=c: _first_signature(c), ""),
                    docstring=_safe(lambda c=c: c.docstring(), ""),
                )
            )
        if extra_names:
            prefix = _prefix_at(source, line, column)
            seen = {c.name for c in items}
            for name, kind in extra_names:
                if name in seen or not name.startswith(prefix):
                    continue
                seen.add(name)
                items.append(Completion(name=name, complete=name[len(prefix) :], type=kind))
        return items
    except Exception:
        return []


def _first_signature(completion) -> str:
    sigs = completion.get_signatures()
    return sigs[0].to_string() if sigs else ""


def _prefix_at(source: str, line: int, column: int) -> str:
    lines = source.splitlines()
    if source.endswith("\n"):
        lines.append("")
    if not 1 <= line <= len(lines):
        return ""
    text = lines[line - 1][:column]
    start = len(text)
    while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
        start -= 1
    return text[start:]


def signature_help(
    source: str, line: int, column: int, path: str | None = None
) -> str | None:
    """Return ``"f(x)"`` plus the first docstring line for the call at the cursor."""
    try:
        sigs = jedi.Script(source, path=path).get_signatures(line, column)
        if not sigs:
            return None
        sig = sigs[0]
        text = sig.to_string()
        doc = (sig.docstring(raw=True) or "").strip()
        first = doc.splitlines()[0].strip() if doc else ""
        return f"{text}\n{first}" if first else text
    except Exception:
        return None


class _Worker(QObject):
    completions_ready = pyqtSignal(int, list)
    signature_ready = pyqtSignal(int, object)

    @pyqtSlot(int, str, int, int, object, object)
    def do_complete(self, request_id, source, line, column, path, extra_names) -> None:
        self.completions_ready.emit(request_id, complete(source, line, column, path, extra_names))

    @pyqtSlot(int, str, int, int, object)
    def do_signature(self, request_id, source, line, column, path) -> None:
        self.signature_ready.emit(request_id, signature_help(source, line, column, path))


class CompletionEngine(QObject):
    """Runs jedi in a worker thread. Callers must ignore replies with stale ids."""

    completions_ready = pyqtSignal(int, list)
    signature_ready = pyqtSignal(int, object)
    _complete_requested = pyqtSignal(int, str, int, int, object, object)
    _signature_requested = pyqtSignal(int, str, int, int, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread = QThread()
        self._worker = _Worker()
        self._worker.moveToThread(self._thread)
        self._complete_requested.connect(self._worker.do_complete)
        self._signature_requested.connect(self._worker.do_signature)
        self._worker.completions_ready.connect(self.completions_ready)
        self._worker.signature_ready.connect(self.signature_ready)
        self._thread.start()

    def request(
        self,
        request_id: int,
        source: str,
        line: int,
        column: int,
        path: str | None = None,
        extra_names: Sequence[tuple[str, str]] = (),
    ) -> None:
        """Ask for completions; answered by ``completions_ready(request_id, items)``."""
        self._complete_requested.emit(request_id, source, line, column, path, list(extra_names))

    def request_signature(
        self, request_id: int, source: str, line: int, column: int, path: str | None = None
    ) -> None:
        """Ask for a calltip; answered by ``signature_ready(request_id, text_or_None)``."""
        self._signature_requested.emit(request_id, source, line, column, path)

    def shutdown(self) -> None:
        """Stop the worker thread and wait for it."""
        self._thread.quit()
        self._thread.wait()
