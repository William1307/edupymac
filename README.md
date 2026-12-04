# edupymac

A simple, education-first Python IDE for macOS, inspired by
[EduPython](http://edupython.free.fr/). EduPython is only available on Windows.

edupymac copies EduPython's layout and its French menus, while behaving like a normal
Mac app. It ships with the libraries lycée students use most: `lycee`, numpy, matplotlib,
scipy, sympy, pandas and Pillow. Jupyter and others install from the Outils menu.

> edupymac is an independent project. It is not affiliated with EduPython
> (Vincent Maille) or PyScripter, whose ideas inspired it.

## Status

| Phase | What | State |
|---|---|---|
| 0 | Reference capture of EduPython (`docs/reference.md`) | ✅ from the docs (a few ❓ left for a Windows install) |
| 1 | Skeleton: EduPython layout, menus and shortcuts, status bar, layout persistence | ✅ |
| 2 | Code editor (QScintilla tabs, open/save, search) | ✅ |
| 3 | Run in a separate Python process (output, `input()`, stop) | ✅ |
| 4 | Interactive console | ✅ |
| 5 | Debugger, variables, watches, call stack | ✅ |
| 6 | Completion, templates, examples, `lycee` help, external tool launchers (Jupyter, DB Browser for SQLite…) | ✅ |
| 7 | Packaged `.app` / DMG with the scientific libraries | ✅ local build (Apple Silicon, ad-hoc signed) |

## Develop

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run python -m edupymac   # launch the IDE
uv run pytest               # tests (run headless)
uv run ruff check . && uv run ruff format .
```

## Build the app

```sh
scripts/package_macos.sh    # → dist/edupymac-<version>.dmg
```

The script builds the app with [Briefcase](https://briefcase.readthedocs.io/). Students' programs
run on a second, standalone Python bundled in the app, because Briefcase's Python has no tkinter
(turtle). That interpreter comes with `lycee`, numpy, matplotlib, scipy, sympy, pandas and Pillow;
students add others with Outils → Installation d'un nouveau module.

The app is ad-hoc signed and runs on Apple Silicon Macs only. The first time, open it with
right-click → **Ouvrir**.

## Layout

- `src/edupymac/actions.py`: the French menu tree and its shortcuts, declared as data.
  Each action has a stable id, for example `window.commands["run"]`.
- `src/edupymac/main_window.py`: the main window, panels, toolbar and menu wiring.
- `src/edupymac/settings.py`: persistent settings (layout, font size, recent files).

## Licence

GPL-3.0-or-later (see `LICENSE`), as required by PyQt6 and QScintilla.
