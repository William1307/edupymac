# edupymac: agent instructions

edupymac is a macOS rewrite of **EduPython**, the Windows-only French lycée Python IDE
(PyScripter + Python + preinstalled libraries). Goal: indistinguishable from EduPython
(same layout, look, icons and behaviour). Only the menus (in the Mac menu bar) and the
window frame are macOS's. Stack: Python 3.13, PyQt6, PyQt6-QScintilla, uv.
GPL-3.0-or-later.

- `docs/reference.md`: what EduPython does. It is the spec for behaviour and wording.
- `docs/agents/WORKFLOW.md`: how the leader and worker agents cooperate. **Read it.**
- `docs/agents/CONTRACTS.md`: the public interface of every module. Build exactly what
  your section says, so the leader can plug the modules together.

## Commands
```sh
uv sync                                   # first thing in a fresh worktree
uv run pytest -q                          # all tests (headless, QT_QPA_PLATFORM=offscreen)
uv run ruff check . && uv run ruff format --check .
uv run python -m edupymac                 # launch the app
```
A change is done only when all three checks pass.

## Shell and file writing
- One plain command per Bash call: no `&&` or `;` chains and no heredocs (`cat <<EOF`).
  The worker harness has refused them. Create and change files with the Write and Edit tools.

## Code rules
- User-visible text is **French** and matches EduPython's wording when
  `docs/reference.md` gives it. Code, comments, identifiers and commit messages are English.
- Qt: PyQt6 only (QScintilla does not exist for PySide). Use signals for anything a
  caller must react to; never reach into another module's widgets.
- Keep modules self-contained: one package per feature under `src/edupymac/<package>/`.
  A new package exports its public names from `__init__.py`.
- Tests go in `tests/test_<package>_<topic>.py`. Use filenames unique across the repo,
  because tests are a flat folder. Use the `qtbot` fixture (pytest-qt) for widgets. Never
  write to the user's real settings: use the `settings` fixture from `tests/conftest.py`.
- No new dependencies without the leader's agreement (ask in your PR).
- Type hints on public functions. Short docstrings on public classes and methods.

## Code standards
- Truncate any repr shown to users (for example debugger variables) with `reprlib` or an
  explicit maximum length.
- Never modify `sys.path` at import time. Use package-relative imports.
- Load expensive details lazily, and keep slow work (jedi, subprocesses) off the UI thread.

## Qt and macOS testing gotchas
- Keep a reference to dialogs and widgets in tests (a variable, or `qtbot.addWidget`) so they
  are not garbage-collected mid-test.
- Never capture Qt event objects in deferred lambdas or `QTimer.singleShot`: copy the values
  you need first, because the event is freed and the lambda segfaults.
- Don't assume `QMessageBox` button order. Look buttons up by role.
- macOS AF_UNIX socket paths must stay under 104 characters. Use
  `tempfile.mkdtemp(dir="/tmp")` for sockets, not pytest's `tmp_path`.
- Wait with `qtbot.waitUntil` or `qtbot.waitSignal`, never fixed sleeps. Timing tests must
  not be flaky.
- QScintilla only reports cursor moves for a shown, painted widget: call `window.show()`
  in tests that depend on them.
- If tests behave strangely, clear stale bytecode first: `find . -name '*.pyc' -delete`.

## Files only the leader edits
`src/edupymac/main_window.py`, `src/edupymac/actions.py`, `src/edupymac/settings.py`,
`src/edupymac/app.py`, `tests/conftest.py`, `pyproject.toml`, `.github/`, `CLAUDE.md`,
`docs/agents/`. Workers who need a change there describe it in their PR instead.
