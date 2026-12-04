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
- `run_file(path: str, source: str | None = None) -> None`: with `source`, runs that text
  (the unsaved editor buffer) instead of the file; `path` may be `"<title>"` for an untitled
  document. `run_code(code: str) -> None`,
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
  `"banner"` (the Python version greeting) is in the colour set by
  `set_banner_color(color: QColor) -> None`; everything else, typed text included, is in
  the palette's text colour.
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

---

# Round 2

Round 1 modules are on `main`, and `MainWindow` wires them together through
`src/edupymac/editing.py` and `src/edupymac/running.py`, which only the leader edits. Read
them to see how your module will be plugged in. Don't change other packages: if you need a
change outside your lane, describe it in your PR.

## 5. `debugger`: step-by-step debugging (`src/edupymac/backend/`, `src/edupymac/debugview/`)

EduPython (see `docs/reference.md` → Debugging, and `docs/edupython/wiki/images/Debug*.png`):
- Click the margin to set a breakpoint.
- Déboguer (F9) stops at the first breakpoint and highlights the current line.
- Step into (F7), step over (F8), step out (Shift+F8) and run to cursor (F4).
- Variables update live, and Surveillances (watches) show expressions such as `2*k`.
- The console stays usable while paused.
- An uncaught error stops on the error line.

### Protocol additions (`backend/protocol.py` docstring, `runner.py`)
IDE → runner:
- `{"cmd": "debug", "path": str, "breakpoints": {abs_path: [lines]}}`
- `{"cmd": "set_breakpoints", "path": str, "lines": [int]}`: accepted at any time, including while the program runs.
- `{"cmd": "step", "mode": "into" | "over" | "out" | "continue"}`
- `{"cmd": "run_to", "path": str, "line": int}`
- `{"cmd": "set_watches", "expressions": [str]}`
- `{"cmd": "debug_quit"}`

Runner → IDE: `{"ev": "paused", ...}` with these keys:
- `file`, `line`
- `frames`: `[{"file", "line", "function"}]`, outermost first and current frame last, with runner/bdb frames removed
- `locals`, `globals`: lists of `{"name", "type", "repr"}` in the same bounded format as `variables`
- `watches`: `[{"expr", "repr"}]`. An expression that fails gives `"<erreur: NameError>"`-style text.
- `exception`: `null`, or `{"type", "message"}` when stopped on an uncaught error. After
  that pause, any step/continue command ends the run as a normal error: the
  `exception` event, then `done(ok=false)`.

A debug run ends like `run`: with `variables`, then `done`.

Runner rules:
- Use a `bdb.Bdb` subclass in a new `backend/debugger.py`.
- User code still runs on the **main thread**. While paused, the main thread blocks on the command queue.
- Never step into the runner itself, the standard library, or site-packages. Step into only enters the student's files.
- Breakpoints are matched on `os.path.realpath`.
- `exec` while paused runs in the current frame: `f_globals`, with `f_locals` as locals. Output goes to `output` as usual. The runner then sends a fresh `paused` instead of `done`.
- `input()` keeps working during a debug run.

### `PythonClient` additions
- `debug_file(path: str, breakpoints: dict[str, set[int]], source: str | None = None) -> None` (`source` as in `run_file`; breakpoints of an untitled tab are keyed `"<title>"`): only when `"ready"`; the state becomes `"busy"`.
- `set_breakpoints(path: str, lines: set[int]) -> None`: any time while the process is up.
- `step_into()`, `step_over()`, `step_out()`, `resume()` and `run_to(path: str, line: int)`: only while `"paused"`; the state becomes `"busy"`.
- `set_watches(expressions: list[str]) -> None`: any time. Remember the list and send it with the next `debug`. If paused, the runner replies with a fresh `paused`.
- New state `"paused"`, and new signal `paused(dict)` carrying the event dict.
- `run_code` is also allowed while `"paused"`, and the state stays `"paused"`.
- `stop()` while paused sends `debug_quit`. The run then ends with `finished(False)`, with no `exception_raised`. While `"busy"` in a debug run, `stop()` keeps today's behaviour: SIGINT, then kill.

Decided during review of PR #19:
- `debug_file` sends the remembered watches with `set_watches` just before `debug`.
- `set_breakpoints` and `set_watches` are handled on the runner's reader thread, so they work mid-run.
- Step out pauses on the next line of the nearest student caller. With no student caller, it behaves like resume.
- `debug_quit` at an exception pause ends with `done(false)` and no `exception` event.
- While paused, `exec` runs with tracing off, and `needs_more` keeps the state `"paused"`.
- `stop()` while paused also arms the 2 s kill fallback.

### `debugview/` package
- `class CallStackPanel(QTreeWidget)`:
  - columns `Fonction`, `Fichier` (file name only), `Ligne`
  - `set_frames(frames: list[dict]) -> None`: current frame on top, selected
  - `clear_frames() -> None`
  - signal `frame_activated(str path, int line)` on double-click or Enter
- `class WatchesPanel(QWidget)`:
  - a line edit with the placeholder `Expression à surveiller`, plus an `Ajouter` button (Enter also adds)
  - a tree with columns `Expression` and `Valeur`
  - a `Supprimer` button, and the Delete/Backspace key removes the selected row
  - `expressions() -> list[str]`
  - `set_values(values: list[dict]) -> None`: dicts `{"expr", "repr"}`, matched by expression
  - `clear_values() -> None`: keeps the expressions and blanks their values
  - signal `expressions_changed(list)`

## 6. `tools`: Outils menu and the Sorties panel (`src/edupymac/tools/`)

EduPython's Outils menu has three items:
- SQLite Database Browser (Ctrl+B)
- Jupyter: a dialog with a working folder, a "Démarrer le serveur Jupyter" button and an "Installation" button
- Installation d'un nouveau module: pip, with an optional proxy

Output from these tools goes to the **Sorties** panel. Tests must never touch the network or install anything. Use fake executables, meaning small scripts written to `tmp_path` and passed as `python` or `program`.

- `tools/output.py`: `class OutputPanel(QPlainTextEdit)`:
  - read-only, monospace
  - `append_text(text: str) -> None`: appends at the end and keeps the view scrolled to the bottom
  - `clear_output() -> None`
  - `set_font_size(points: int) -> None`
- `tools/sqlite.py`:
  - `SQLITE_DOWNLOAD_URL = "https://sqlitebrowser.org/dl/"`
  - `find_sqlite_browser(search_dirs: list[Path] | None = None) -> Path | None`: looks for `DB Browser for SQLite.app` in the copy bundled in `edupymac.app/Contents/Helpers`, then edupymac's data folder (`data_dir()`), then `/Applications` and `~/Applications`
  - `install_sqlite_browser(dest, progress=None, cancelled=..., url=DMG_URL, sha256=DMG_SHA256) -> Path`: downloads the pinned official dmg, checks its SHA-256, copies the app into `dest`; raises `InstallError` / `InstallCancelled` (French messages) and leaves no partial files. Used by `scripts/package_macos.sh` too
  - `SqliteInstallDialog(parent, dest=None)`: non-modal progress dialog that installs into `data_dir()` on a worker thread, then launches the app; `start()`, `is_running()`, `stop()`, signal `installed(str)`
  - `launch_sqlite_browser(db_path: str | None = None, app: Path | None = None) -> bool`: runs `open -a <app> [db_path]` detached, and returns `False` if the app is not found
  - `show_sqlite_browser_missing(parent, error: str = "") -> None`: the last resort after a failed automatic install: a French QMessageBox explaining how to install it, with a button that opens the download page
- `tools/pip.py`:
  - `class PipInstaller(QObject)`, `__init__(self, python: str, parent=None)`:
    - `install(names: list[str], proxy: str | None = None, upgrade: bool = False) -> None`, run asynchronously with QProcess
    - signals `output(str)` and `finished(bool ok)`
    - `is_running() -> bool`
    - `cancel() -> None`
  - It runs `[python, "-m", "pip", "install", ...names]`, adding `--proxy` and `--upgrade` when asked. If pip is missing ("No module named pip"), it retries with `uv pip install --python <python> ...` when `uv` is on `PATH`. Otherwise it emits a French error and `finished(False)`.
  - `class InstallModuleDialog(QDialog)`, `__init__(self, python: str, parent=None)`:
    - window title `Installation d'un nouveau module`
    - a field labelled `Nom du module` (several names may be separated by spaces), plus `Proxy (facultatif)`
    - buttons `Installer` and `Fermer`
    - a live log
    - signal `output(str)` that relays the log, for Sorties
- `tools/jupyter.py`:
  - `class JupyterServer(QObject)`, `__init__(self, python: str, parent=None)`:
    - `is_installed() -> bool`: runs `python -c "import notebook"`, synchronously with a short timeout
    - `start(folder: Path) -> bool`: runs `python -m notebook --notebook-dir <folder>`
    - `stop() -> None`
    - `is_running() -> bool`
    - signals `output(str)`, `started(str url)` (the URL parsed from the server log), and `stopped()`
  - `class JupyterDialog(QDialog)`, `__init__(self, server: JupyterServer, python: str, folder: Path, parent=None)`:
    - window title `Jupyter`
    - a `Dossier de travail` field with a `Choisir…` button
    - buttons `Démarrer le serveur Jupyter` / `Arrêter le serveur` (one toggles to the other) and `Installation`. Installation installs `notebook` with `PipInstaller`.
    - a status line
    - Once started, it opens the URL with `QDesktopServices`.

## 7. `learning`: Exemples menu, lycee help and preferences (`src/edupymac/learning/`, `src/edupymac/preferences/`)

- **Examples.** About 14 programs **you write yourself**. They must be original and short, with French comments for lycée students. Do **not** copy anything from `docs/edupython/local/`, whose licence is unknown.
  - Put them in `learning/examples/<category>/<nn>_<name>.py`.
  - Categories, in this order: `Bases`, `Lycée`, `Tortue`, `Graphiques`, `Interfaces`, `Fichiers`.
  - Line 1 of each file is `# Titre : <French title>`.
  - `Lycée` examples use `from lycee import *`. `Graphiques` uses matplotlib, `Interfaces` uses tkinter, and `Fichiers` uses csv or sqlite3 with data that the program creates itself.
  - Every example must at least compile. The leader runs them by hand.
  - `learning/examples.py`:
    - `EXAMPLE_CATEGORIES: tuple[str, ...]`
    - `@dataclass(frozen=True) class Example`: `title: str`, `category: str`, `path: Path`, plus a `read_text() -> str` method
    - `list_examples() -> list[Example]`: ordered by category, then file name
- **lycee help.**
  - Download the real `lycee` package to a temp dir (`pip download lycee --no-deps`). Read its source, but don't add it to the project.
  - Document its public functions **in your own words**. Write the data to `learning/lycee_reference.py` as `LYCEE_VERSION: str` and `LYCEE_FUNCTIONS: list[LyceeFunction]`, where `LyceeFunction` is a dataclass with `name`, `signature`, `description` (French) and `example`.
  - `class LyceeHelpDialog(QDialog)`:
    - window title `Aide lycee`
    - a search field, a function list on the left, and HTML details on the right
    - `select(name: str) -> bool`
- **Preferences** (Outils → Options…, and Affichage → Styles… for the theme):
  - `preferences/model.py`: `@dataclass Preferences`:
    - `font_size: int = 13`, clamped to 8–40
    - `theme: str = "sombre"` (`"sombre"` or `"clair"`)
    - `author: str = ""`. Empty means the login name is used in the new-file header.
  - `preferences/dialog.py`: `class PreferencesDialog(QDialog)`, `__init__(self, prefs: Preferences, parent=None)`:
    - window title `Options`
    - `Taille de la police` (spin box), `Thème de l'éditeur` (`Sombre` / `Clair`), and `Nom de l'auteur (en-tête des nouveaux fichiers)`
    - OK / Annuler
    - `preferences() -> Preferences`: returns the edited values
    - `focus_theme() -> None`: puts the focus on the theme choice, for Styles…
  - The leader persists the values in `settings.py`: don't touch it.

## 8. `completion`: jedi completion in the editor and the console (`src/edupymac/completion/`)

EduPython: **Tab** completes, and the popup shows the docstring beside the list (for example after `import random` / `random.`). A calltip appears after `(`. `jedi` is already a dependency.

- `completion/engine.py`:
  - `@dataclass(frozen=True) class Completion`:
    - `name: str`
    - `complete: str`: the text to insert after the cursor
    - `type: str`: jedi's type, such as `"function"`, `"module"` or `"keyword"`
    - `signature: str`
    - `docstring: str`
  - `complete(source: str, line: int, column: int, path: str | None = None, extra_names: Sequence[tuple[str, str]] = ()) -> list[Completion]`:
    - `line` is 1-based; `column` is the 0-based character offset in that line, as in jedi
    - `extra_names` are `(name, type)` pairs from the runtime namespace. They are added if they match the typed prefix and jedi doesn't already return them.
    - Never raises: returns `[]` on any jedi error.
  - `signature_help(source, line, column, path=None) -> str | None`: e.g. `"carre(x)"`, followed by the first line of the docstring.
  - `class CompletionEngine(QObject)`:
    - jedi runs in a worker `QThread` and never blocks the UI
    - `request(request_id: int, source, line, column, path=None, extra_names=()) -> None`, answered by the signal `completions_ready(int, list)`
    - `request_signature(request_id, source, line, column, path=None) -> None`, answered by `signature_ready(int, object)`, where the object is a `str` or `None`
    - `shutdown() -> None`
- `completion/popup.py`: `class CompletionPopup(QFrame)`:
  - a tool-window popup with a list showing the name and type icon, and a docstring pane beside it
  - `show_completions(items: list[Completion], global_pos: QPoint) -> None`
  - Up/Down navigate. Enter and Tab accept, emitting `accepted(Completion)`. Esc closes.
  - `filter(prefix: str) -> None`: called as the user keeps typing; it closes itself when nothing matches
- `completion/editor.py`: `class EditorCompleter(QObject)`, `__init__(self, engine, parent=None)`:
  - `attach(editor: CodeEditor) -> None` and `detach(editor) -> None`, using an event filter. Don't change the editor package.
  - **Tab** opens completion when there is no selection and the character before the cursor is an identifier character or `.`. Otherwise Tab is left to the editor, which indents.
  - Typing `.` opens completion after 250 ms.
  - Typing `(` shows the signature as a QScintilla calltip (`SCI_CALLTIPSHOW`).
  - A single match is inserted directly.
  - A reply whose id is not the latest request is ignored.
- `completion/console.py`: `class ConsoleCompleter(QObject)`, `__init__(self, engine, parent=None)`:
  - `attach(console: ConsoleWidget) -> None`: Tab completes the current input line
  - Read the input as the text after the console's public `PROMPT` / `CONTINUATION_PROMPT` in the last block, and insert with `textCursor()`. Don't change the console package.
  - The jedi source is the import lines of the console `history()`, followed by the current line.
  - `set_namespace(items: list[dict]) -> None`: the backend `variables` items (`name`, `type`), passed as `extra_names`
