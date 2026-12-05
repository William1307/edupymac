"""Wires the debugger: step actions, breakpoints, current line, call stack and watches."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject

from edupymac.editor import CodeEditor

if TYPE_CHECKING:
    from edupymac.main_window import MainWindow

STEP_ACTIONS = ("step_into", "step_over", "step_out", "run_to_cursor")


class DebugController(QObject):
    """Déboguer (F9, then F9 again to continue), F7/F8/Shift+F8 steps, F4 run to cursor."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.w = window
        self.running = window.running
        self.client = window.running.client
        self._shown_debug_docks = False

        c = window.commands
        for action_id, slot in {
            "debug": self.debug_or_continue,
            "step_into": self.client.step_into,
            "step_over": self.client.step_over,
            "step_out": self.client.step_out,
            "run_to_cursor": self.run_to_cursor,
        }.items():
            c[action_id].triggered.connect(slot)
            c[action_id].setProperty("implemented", True)

        self.client.paused.connect(self._on_paused)
        self.client.finished.connect(self._end_of_run)
        self.client.restarted.connect(self._end_of_run)
        self.client.state_changed.connect(self._on_state_changed)
        window.callstack.frame_activated.connect(self.running.open_location)
        window.watches.expressions_changed.connect(self.client.set_watches)
        window.editor_tabs.current_editor_changed.connect(self._wire_editor)
        window.editor_tabs.current_editor_changed.connect(self.refresh_breakpoints)
        window.breakpoints.location_activated.connect(self.running.open_location)
        self._on_state_changed(self.client.state)

    # ---- commands ---------------------------------------------------
    def debug_or_continue(self) -> bool:
        """Start debugging the current file, or continue when paused."""
        if self.client.state == "paused":
            self.client.resume()
            return True
        target = self.running.run_target(self.w.editor_tabs.current_editor())
        if target is None:
            return False
        name, source = target
        self.running.announce_restart()
        self.w.docks["console"].raise_()
        self.client.debug_file(name, self.all_breakpoints(), source)
        return True

    def run_to_cursor(self) -> None:
        editor = self.w.editor_tabs.current_editor()
        if editor is None:
            return
        line = editor.getCursorPosition()[0] + 1
        self.client.run_to(self.breakpoint_key(editor), line)

    def breakpoint_key(self, editor: CodeEditor) -> str:
        """How the runner names ``editor``'s file: its real path, or ``"<module1>"``."""
        name = self.running.run_name(editor)
        return name if name.startswith("<") else os.path.realpath(name)

    def all_breakpoints(self) -> dict[str, set[int]]:
        """Breakpoints of every open document, keyed by ``breakpoint_key``."""
        return {
            self.breakpoint_key(editor): set(editor.breakpoints())
            for editor in self.w.editor_tabs.editors()
            if editor.breakpoints()
        }

    def _wire_editor(self, editor: CodeEditor | None) -> None:
        """Send breakpoint changes to the runner as they happen (they work mid-run)."""
        if editor is None or editor.property("edupymac_debug_wired"):
            return
        editor.setProperty("edupymac_debug_wired", True)
        editor.breakpoints_changed.connect(lambda e=editor: self._send_breakpoints(e))

    def refresh_breakpoints(self, *_args) -> None:
        """Show every open document's breakpoints in the Points d'arrêts panel."""
        self.w.breakpoints.set_breakpoints(self.all_breakpoints())

    def _send_breakpoints(self, editor: CodeEditor) -> None:
        self.refresh_breakpoints()
        if self.client.state in ("busy", "paused", "ready"):
            self.client.set_breakpoints(self.breakpoint_key(editor), set(editor.breakpoints()))

    # ---- events -----------------------------------------------------
    def _on_paused(self, event: dict) -> None:
        self.running.flush_output()
        self._clear_current_lines()
        editor = self.running.editor_at(event["file"])
        if editor is not None:
            editor.set_current_line(event["line"])
        frames = event.get("frames") or []
        self.w.callstack.set_frames(frames)
        self.w.watches.set_values(event.get("watches") or [])
        # In a function, show its locals; at module level locals and globals are the same.
        items = event.get("locals") if len(frames) > 1 else event.get("globals")
        self.w.variables.set_variables(items or [])
        error = event.get("exception")
        if error:
            self.w.statusBar().showMessage(
                f"Arrêt sur erreur : {error['type']}: {error['message']}"
            )
        else:
            self.w.statusBar().showMessage(f"Pause ligne {event['line']}")
        if not self._shown_debug_docks:
            self._shown_debug_docks = True
            self.w.docks["callstack"].show()
        self.w.docks["variables"].raise_()
        self.w.console.show_prompt()  # the console stays usable while paused

    def _end_of_run(self, *_args) -> None:
        self._clear_current_lines()
        self.w.callstack.clear_frames()
        self.w.watches.clear_values()

    def _clear_current_lines(self) -> None:
        for editor in self.w.editor_tabs.editors():
            editor.set_current_line(None)

    def _on_state_changed(self, state: str) -> None:
        c = self.w.commands
        c["debug"].setEnabled(state in ("ready", "paused"))
        for action_id in STEP_ACTIONS:
            c[action_id].setEnabled(state == "paused")
