"""Wires the Python backend to the console, editor, Variables panel, menus and status bar."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QInputDialog, QLineEdit, QMessageBox

from edupymac.backend import PythonClient

if TYPE_CHECKING:
    from edupymac.main_window import MainWindow

RESTART_MESSAGE = "*** Console de processus distant Réinitialisée ***"
STOP_QUESTION = "Un programme est en cours d'exécution. Voulez-vous l'arrêter ?"
OUTPUT_FLUSH_MS = 30  # batch print() floods so the console stays responsive


class RunController(QObject):
    """Run / Run selection / Stop / Restart, the interactive console and ``input()``."""

    def __init__(self, window: MainWindow, client: PythonClient | None = None) -> None:
        super().__init__(window)
        self.w = window
        self.console = window.console
        self.client = client if client is not None else PythonClient(parent=self)
        self._chunks: list[tuple[str, str]] = []
        self._flush_timer = QTimer(self)
        self._flush_timer.setSingleShot(True)
        self._flush_timer.setInterval(OUTPUT_FLUSH_MS)
        self._flush_timer.timeout.connect(self.flush_output)
        self._started = False
        self._banner_shown = False
        self._state = "inactive"
        self._run_after_stop = False

        c = window.commands
        for action_id, slot in {
            "run": self.run_current_file,
            "run_selection": self.run_selection,
            "stop": self.client.stop,
            "restart": self.restart,
        }.items():
            c[action_id].triggered.connect(slot)
            c[action_id].setProperty("implemented", True)

        cl = self.client
        cl.output.connect(self._on_output)
        cl.input_requested.connect(self._on_input_requested)
        cl.needs_more.connect(self._on_needs_more)
        cl.exception_raised.connect(self._on_exception)
        cl.variables_changed.connect(window.variables.set_variables)
        cl.finished.connect(self._on_finished)
        cl.state_changed.connect(self._on_state_changed)
        cl.restarted.connect(self._on_restarted)

        self.console.submitted.connect(self._on_console_line)
        window.messages.location_activated.connect(self.open_location)
        self.console.location_activated.connect(self.open_location)
        self._on_state_changed(cl.state)

    # ---- lifecycle --------------------------------------------------
    def start(self) -> None:
        """Start the Python process; the prompt appears once it is ready."""
        self._started = True
        self.client.start()

    def restart(self) -> None:
        """Exécuter → Réinitialiser: a fresh interpreter, variables cleared."""
        self._started = True
        self.flush_output()
        self.client.restart()
        self.announce_restart()

    def shutdown(self) -> None:
        self._flush_timer.stop()
        self.client.shutdown()

    # ---- commands ---------------------------------------------------
    def run_name(self, editor) -> str:
        """The file name a run of ``editor`` reports: its path, or ``"<module1>"`` if untitled."""
        tabs = self.w.editor_tabs
        path = tabs.path_of(editor)
        return str(path) if path is not None else f"<{tabs.title_of(editor)}>"

    def run_target(self, editor) -> tuple[str, str] | None:
        """The file name and text to run for ``editor``, as EduPython does: never saved first.

        ``None`` if there is nothing to run or the interpreter isn't ready.
        """
        if editor is None or not self._ready():
            return None
        return self.run_name(editor), editor.text()

    def run_current_file(self) -> bool:
        """Run the current document's text as a script, without saving it.

        While a program runs, EduPython asks whether to stop it, then runs once it has stopped.
        """
        if self.client.state in ("busy", "paused"):
            if self.ask_stop():
                self._run_after_stop = True
                self.client.stop()
            return False
        target = self.run_target(self.w.editor_tabs.current_editor())
        if target is None:
            return False
        self.announce_restart()  # each run starts from a fresh namespace, as in EduPython
        self.w.docks["console"].raise_()
        self.client.run_file(*target)
        return True

    def run_selection(self) -> bool:
        """Run the selected lines (or the current line) in the console's namespace."""
        editor = self.w.editor_tabs.current_editor()
        if editor is None or not self._ready(allow_paused=True):
            return False
        code = editor.code_to_run_selection().replace("\r\n", "\n").replace("\r", "\n")
        code = code.replace(" ", "\n")
        if not code.strip():
            return False
        self.w.docks["console"].raise_()
        self.client.run_code(code)
        return True

    def ask_stop(self) -> bool:
        """Ask "stop the running program?"; True if the user says yes."""
        answer = QMessageBox.question(
            self.w,
            "edupymac",
            STOP_QUESTION,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _ready(self, allow_paused: bool = False) -> bool:
        if self.client.state == "ready" or (allow_paused and self.client.state == "paused"):
            return True
        message = {
            "busy": "Un programme est déjà en cours d'exécution.",
            "error": "L'interpréteur s'est arrêté : utilisez Exécuter → Réinitialiser.",
        }.get(self.client.state, "L'interpréteur démarre…")
        self.w.statusBar().showMessage(message, 4000)
        return False

    # ---- console ----------------------------------------------------
    def _on_console_line(self, line: str) -> None:
        if self.client.state in ("ready", "paused"):  # the console works while paused too
            self.client.run_code(line)
        else:
            self.console.show_prompt()

    def _on_needs_more(self) -> None:
        self.flush_output()
        self.console.show_prompt(continuation=True)

    def _on_finished(self, _ok: bool) -> None:
        self.flush_output()
        self.console.show_prompt()

    def _on_exception(self, event: dict) -> None:
        """Print the traceback, list the error in Messages and put the cursor on its line."""
        self._on_output(event.get("text", ""), "stderr")
        summary = f"{event.get('type', 'Erreur')}: {event.get('message', '')}"
        for frame in reversed(event.get("frames") or []):
            editor = self.open_editor(frame["file"])
            if editor is not None:
                self.w.messages.add_message(summary, frame["file"], frame["line"])
                self.w.editor_tabs.setCurrentWidget(editor)
                editor.go_to_line(frame["line"])
                return
        self.w.messages.add_message(summary)

    def open_editor(self, name: str):
        """The open tab for a runner file name (a path or ``"<module1>"``), without opening one."""
        tabs = self.w.editor_tabs
        for editor in tabs.editors():
            path = tabs.path_of(editor)
            if self.run_name(editor) == name or (
                path is not None and os.path.realpath(path) == os.path.realpath(name)
            ):
                return editor
        return None

    def _on_restarted(self) -> None:
        """The process ignored Stop and was killed: say so and give the prompt back."""
        self.flush_output()
        self.announce_restart()

    def banner(self) -> str:
        """EduPython's console greeting, with the interpreter's own version."""
        version = " ".join(self.client.python_version.split())
        return (
            f"*** Python {version} on {self.client.python_platform}. ***\n"
            "*** Distant Python engine is active ***\n"
        )

    def announce_restart(self) -> None:
        self.flush_output()
        self.w.variables.clear_variables()
        self.w.messages.clear_messages()
        self.console.print_info(RESTART_MESSAGE)

    def _on_input_requested(self, prompt: str) -> None:
        """input() and demande(): EduPython asks in a small "Python input" dialog."""
        self.flush_output()
        text, ok = QInputDialog.getText(
            self.w, "Python input", prompt or "Entrée :", QLineEdit.EchoMode.Normal
        )
        if ok:
            self.console.append_output(f"{prompt}{text}\n", "stdout")
        self.client.send_input(text if ok else None)

    def open_location(self, path: str, line: int) -> None:
        editor = self.editor_at(path)
        if editor is not None:
            editor.go_to_line(line)

    def editor_at(self, path: str):
        """Show the tab a traceback or the debugger names: a file, or an untitled ``<module1>``."""
        if not path.startswith("<"):
            return self.w.editing.open_path(path)
        tabs = self.w.editor_tabs
        for editor in tabs.editors():
            if tabs.path_of(editor) is None and self.run_name(editor) == path:
                tabs.setCurrentWidget(editor)
                editor.setFocus()
                return editor
        return None  # "<console>", or a tab closed since

    # ---- output -----------------------------------------------------
    def _on_output(self, text: str, stream: str) -> None:
        if not text:
            return
        if self._chunks and self._chunks[-1][1] == stream:
            self._chunks[-1] = (self._chunks[-1][0] + text, stream)
        else:
            self._chunks.append((text, stream))
        if not self._flush_timer.isActive():
            self._flush_timer.start()

    def flush_output(self) -> None:
        """Write the buffered output to the console now."""
        self._flush_timer.stop()
        chunks, self._chunks = self._chunks, []
        for text, stream in chunks:
            self.console.append_output(text, stream)

    # ---- state ------------------------------------------------------
    def _on_state_changed(self, state: str) -> None:
        previous, self._state = self._state, state
        self.w.set_engine_state(state)
        c = self.w.commands
        c["run"].setEnabled(state in ("ready", "busy", "paused"))  # busy: asks to stop first
        c["run_selection"].setEnabled(state in ("ready", "paused"))
        c["stop"].setEnabled(state in ("busy", "paused"))
        c["restart"].setEnabled(self._started)
        self.console.set_input_enabled(state in ("ready", "paused"))
        bar = self.w.statusBar()
        if state == "busy":
            bar.showMessage("Exécution en cours…")
        elif state == "ready":
            bar.showMessage("Prêt", 3000)
            if previous in ("inactive", "error"):  # a new interpreter is up
                if not self._banner_shown and self.client.python_version:
                    self._banner_shown = True
                    self.console.append_output(self.banner(), "banner")
                self.console.show_prompt()
            if self._run_after_stop:
                self._run_after_stop = False
                QTimer.singleShot(0, self.run_current_file)
        elif state == "error":
            self._run_after_stop = False
            bar.showMessage("L'interpréteur s'est arrêté.")
