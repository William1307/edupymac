# Module contracts

Each section is one worker task. The leader wires the modules together in
`main_window.py`, so build **exactly** these public names, signatures and signals. You may
add private helpers freely. Lines are **1-based** everywhere. Use **French** for
user-visible text.

---

## 1. `editor`: code editor and tabs (`src/edupymac/editor/`)

EduPython's editor is PyScripter's SynEdit. Rebuild it with **QScintilla** (`PyQt6.Qsci`).

### `editor/widget.py`: `class CodeEditor(QsciScintilla)`
- `__init__(self, parent=None)`
- Python lexer, monospace font (Menlo on macOS), UTF-8.
- Margins: line numbers; a **breakpoint margin** (click toggles a red dot on that line);
  a fold margin.
- Indentation: 4 spaces, auto-indent, extra indent after a line ending in `:`.
  **Tab / Shift+Tab indent / unindent the selected lines.**
- Brace matching, current-line highlight, a 100-column edge guide.
- `set_theme(name: str) -> None`: `"sombre"` (default, dark, like EduPython) or `"clair"`.
- `set_font_size(points: int) -> None`
- **Ctrl+wheel** (Cmd on Mac) emits `zoom_requested(int)` (+1/-1) and does **not** zoom by
  itself. The main window owns the font size.
- Breakpoints:
  - `toggle_breakpoint(line: int) -> None`
  - `breakpoints() -> set[int]`
  - `clear_breakpoints() -> None`
  - signal `breakpoints_changed()`
- Debugger line: `set_current_line(line: int | None) -> None` (a highlighted arrow marker;
  `None` clears it).
- `toggle_comment() -> None`: adds or removes `# ` on the selected lines (or the current line).
- `code_to_run_selection() -> str`: the selected text, or the current line if there is no
  selection.
- Search:
  - `find(text: str, *, forward: bool = True, case_sensitive: bool = False, whole_word: bool = False, wrap: bool = True) -> bool`
  - `replace_all(text: str, replacement: str, *, case_sensitive: bool = False) -> int`
- `go_to_line(line: int) -> None`: moves the cursor there and makes it visible.
- Signal `cursor_moved(int line, int column)` (both 1-based).
- The built-in `modificationChanged(bool)` signal and `isModified()` are used as they are.

### `editor/tabs.py`: `class EditorTabs(QTabWidget)`
- `__init__(self, parent=None, confirm_discard: Callable[[str], str] | None = None)`.
  `confirm_discard(title)` returns `"save"`, `"discard"` or `"cancel"`. Default: a French
  `QMessageBox` ("Enregistrer les modifications de « module1 » ?"). Tests inject a lambda.
- `new_document(text: str = "", title: str | None = None) -> CodeEditor`: default titles
  `module1`, `module2`, … like EduPython.
- `open_file(path: str | Path) -> CodeEditor`: if the file is already open, focuses that
  tab instead. Reads UTF-8 (falls back to latin-1).
- `save(editor: CodeEditor | None = None) -> bool`: an untitled document goes to `save_as`.
- `save_as(editor: CodeEditor | None = None, path: str | Path | None = None) -> bool`: no
  path means a `QFileDialog` ("Enregistrer sous", filter "Python (*.py)").
- `save_all() -> bool`
- `close_editor(editor: CodeEditor | None = None) -> bool`: asks `confirm_discard` when
  modified. Returns `False` if cancelled.
- `close_all() -> bool`
- `current_editor() -> CodeEditor | None`, `editors() -> list[CodeEditor]`,
  `path_of(editor) -> Path | None`, `title_of(editor) -> str`
- Tab text is the file name (or `moduleN`), with a trailing ` *` when modified. The tooltip
  is the full path.
- Signals:
  - `current_editor_changed(object)`: CodeEditor or None
  - `file_opened(str path)`
  - `file_saved(str path)`
  - `cursor_moved(int line, int column)`: forwarded from the current editor
  - `modified_changed(bool)`: the current editor's flag
  - `zoom_requested(int)`: forwarded
- Closing the last tab leaves zero tabs (the leader shows the welcome page).

---

## 2. `backend`: running student code (`src/edupymac/backend/`)

Student code runs in a **separate Python process**, like PyScripter's remote engine, so a
crash or infinite loop never freezes the IDE.

### Transport
The IDE creates a `QLocalServer` (a Unix socket in a temp directory). It starts
`[python, -u, <path to runner.py>, <socket path>]` with `QProcess`. The runner connects
with `socket.AF_UNIX`. Messages are **newline-delimited JSON** (UTF-8).

The runner must not use Qt (plain stdlib only). It runs with the student interpreter,
which is `sys.executable` for now.

### `backend/protocol.py`
Message constructors and parsing shared by both sides (`encode(msg: dict) -> bytes`,
`decode_lines(buffer: bytes) -> tuple[list[dict], bytes]`) and these message types:

| Direction | Message |
|---|---|
| IDE → runner | `{"cmd": "run", "path": str}`: run a file in a **fresh** `__main__` namespace (`__file__` set, cwd and `sys.path[0]` = the file's folder) |
| IDE → runner | `{"cmd": "exec", "code": str}`: one console line or a selection, run in the **current** namespace (variables from the last run stay usable) |
| IDE → runner | `{"cmd": "input_reply", "value": str \| null}`: `null` means the user cancelled |
| runner → IDE | `{"ev": "ready"}` |
| runner → IDE | `{"ev": "output", "stream": "stdout"\|"stderr", "text": str}` |
| runner → IDE | `{"ev": "input_request", "prompt": str}`: sent by `input()` (and so by `lycee.demande`) |
| runner → IDE | `{"ev": "more"}`: the console line is an incomplete statement (use `codeop`), so the IDE shows `... ` |
| runner → IDE | `{"ev": "exception", "type": str, "message": str, "text": str, "frames": [{"file": str, "line": int, "function": str}]}`: `text` is the formatted traceback without runner-internal frames |
| runner → IDE | `{"ev": "done", "ok": bool}`: the end of every `run` / complete `exec` |
| runner → IDE | `{"ev": "variables", "items": [{"name": str, "type": str, "repr": str}]}`: sent before `done`. Globals of the namespace, without dunder names or modules, `repr` cut to 200 chars |

### `backend/runner.py`
- **The main thread runs user code** (tkinter/turtle and matplotlib need it on macOS). A
  reader thread receives commands and puts them in a queue.
- `sys.stdout` and `sys.stderr` are replaced by writers that send `output` events
  (line-buffered or flushed).
- `builtins.input` sends `input_request` and blocks for `input_reply`. A `null` reply
  raises `KeyboardInterrupt`.
- `KeyboardInterrupt` (SIGINT from Stop) ends the run cleanly with
  `done {"ok": false}` and the output text `"KeyboardInterrupt"`.
- Sets `MPLBACKEND=macosx` before user code if `MPLBACKEND` is unset.

### `backend/client.py`: `class PythonClient(QObject)`
- `__init__(self, python: str | None = None, parent=None)`
- `start() -> None` (async; emits `state_changed("ready")` once the runner says `ready`),
  `restart() -> None`, `shutdown() -> None`
- `run_file(path: str) -> None`, `run_code(code: str) -> None`,
  `send_input(value: str | None) -> None`
- `stop() -> None`: SIGINT. If there is no `done` within 2 s, kill the process, restart it,
  and emit `restarted`.
- `state -> str` (property): one of `"inactive"`, `"ready"`, `"busy"`, `"error"` (the same
  names as `MainWindow.set_engine_state`)
- `is_busy() -> bool`
- Signals:
  - `output(str text, str stream)`
  - `input_requested(str prompt)`
  - `needs_more()`
  - `exception_raised(dict)`
  - `variables_changed(list)`
  - `finished(bool ok)`
  - `state_changed(str)`
  - `restarted()`
- `run_file` / `run_code` while busy do nothing and return (the leader asks the user first).
- Decided during review of PR #8:
  - `needs_more` leaves the state `"ready"`; the next console line goes through `run_code`.
  - When Stop has to kill, only `restarted` is emitted (no `finished`); the state goes
    `"inactive"` then `"ready"`.
  - A crash emits `finished(False)` if a run was in progress, then `state_changed("error")`.
  - The runner is started with `python -u -P`, so `backend/` is never on `sys.path`.
- Text the process writes directly to its stdout/stderr (C extensions, subprocesses) is
  also forwarded as `output`.

---

## 3. `console`: the Python console widget (`src/edupymac/console/`)

### `console/widget.py`: `class ConsoleWidget(QPlainTextEdit)`
A REPL view that knows nothing about processes. The leader connects it to `PythonClient`.
- Prompt `>>> `. The continuation prompt is `... `. Only the text after the current prompt
  is editable: no deleting the prompt or earlier output; the cursor is clamped.
- **Enter** emits `submitted(str)` with the current input line, adds it to the history, and
  stops accepting input until the leader calls `show_prompt()`.
- **↑ / ↓** browse the history (as in EduPython).
- Pasting several lines submits them one by one (each line emits `submitted`).
- `show_prompt(continuation: bool = False) -> None`
- `append_output(text: str, stream: str = "stdout") -> None`: inserted **above** the current
  prompt line, if one is shown. `stderr` is in red. `"info"` is in a muted colour.
- `print_info(text: str) -> None`: e.g. `*** Console de processus distant Réinitialisée ***`
- `clear_console() -> None`
- `set_font_size(points: int) -> None`
- `set_input_enabled(enabled: bool) -> None`
- Traceback lines that match `File "<path>", line <n>` look like links. Clicking one emits
  `location_activated(str path, int line)`.
- Ctrl+wheel emits `zoom_requested(int)` (like the editor).
- `history() -> list[str]`
- Signals: `submitted(str)`, `location_activated(str, int)`, `zoom_requested(int)`

---

## 4. `panels`: side and bottom panels (`src/edupymac/panels/`)

### `panels/outline.py`: Explorateur de code
- `@dataclass OutlineNode`: `kind: str` (`"imports"`, `"import"`, `"globals"`,
  `"variable"`, `"function"`, `"class"`, `"method"`), `name: str`, `line: int`,
  `children: list[OutlineNode]`
- `parse_outline(source: str) -> list[OutlineNode]`, based on `ast`. Top level, in order:
  - an `imports` group (only if there are imports)
  - a `globals` group (module-level assigned names, deduplicated, first line wins)
  - then functions and classes in source order, with methods as children of classes

  On a `SyntaxError`, return the outline of the code **before** the error line (try
  truncating), and never raise.
- `class OutlinePanel(QTreeWidget)`:
  - `set_source(text: str) -> None`
  - `clear_outline() -> None`
  - group labels `Imports` and `Globals` (as in EduPython), with distinct icons per kind
  - expanded by default
  - signal `line_activated(int)` on click / Enter

### `panels/file_explorer.py`: Explorateur de fichiers
- `class FileExplorer(QWidget)`:
  - a QTreeView on QFileSystemModel
  - a small toolbar: up one folder, home, choose folder (`QFileDialog`)
  - shows folders plus `*.py *.pyw *.txt *.csv *.json *.db *.sqlite *.ipynb *.md`
- `set_root(path: str | Path) -> None`, `root() -> Path`
- Double-click on a file emits `file_activated(str path)`.

### `panels/variables.py`: Variables
- `class VariablesPanel(QTreeWidget)`:
  - columns `Nom`, `Type`, `Valeur`
  - one top-level `globals` item, expanded
- `set_variables(items: list[dict]) -> None`: dicts `{"name", "type", "repr"}` (the backend
  format)
- `clear_variables() -> None`
