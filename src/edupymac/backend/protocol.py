"""Wire format shared by the IDE and the runner: newline-delimited UTF-8 JSON.

Commands (IDE -> runner): ``run`` (path, source), ``exec``, ``input_reply``, and for the
debugger ``debug`` (path, breakpoints, source), ``set_breakpoints`` (path, lines), ``step``
(mode: into, over, out, continue), ``run_to`` (path, line), ``set_watches`` (expressions),
``debug_quit``.
Events (runner -> IDE): ``ready``, ``output``, ``input_request``, ``more``,
``exception``, ``done``, ``variables``, and ``paused`` (file, line, frames, locals, globals,
watches, exception). See ``docs/agents/CONTRACTS.md``.

This module is stdlib only: the runner imports it without Qt.
"""

from __future__ import annotations

import json


def encode(msg: dict) -> bytes:
    """Serialize one message as a single UTF-8 JSON line ending in a newline."""
    return json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\n"


def decode_lines(buffer: bytes) -> tuple[list[dict], bytes]:
    """Parse every complete line of ``buffer``.

    Returns the decoded messages and the trailing incomplete bytes, to be
    prepended to the next chunk.
    """
    *lines, rest = buffer.split(b"\n")
    messages = [json.loads(line.decode("utf-8")) for line in lines if line.strip()]
    return messages, rest
