<p align="center">
  <img src="src/edupymac/resources/edupymac.svg" alt="edupymac" width="160">
</p>

<h1 align="center">edupymac</h1>

<p align="center">
  <b>L'environnement Python du lycée, natif sur Mac.</b><br>
  A simple, education-first Python IDE for macOS, in the spirit of
  <a href="http://edupython.free.fr/">EduPython</a>.
</p>

<p align="center">
  <a href="https://github.com/William1307/edupymac/releases/latest"><img alt="Download" src="https://img.shields.io/github/v/release/William1307/edupymac?label=T%C3%A9l%C3%A9charger&style=for-the-badge&color=2f6fd0"></a>
</p>

<p align="center">
  <a href="https://github.com/William1307/edupymac/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/William1307/edupymac/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="macOS Apple Silicon" src="https://img.shields.io/badge/macOS-Apple%20Silicon-black?logo=apple">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-ffd43b?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <img src="docs/images/screenshot.png" alt="edupymac: the editor, the Python console and EduPython's toolbar" width="860">
</p>

EduPython is the Python IDE that French lycées use, but it only runs on Windows.
edupymac brings the same window to the Mac: the same layout, toolbar and French menus,
running natively on Apple silicon. The menus sit in the Mac menu bar, and the theme
follows macOS light and dark mode.

## Pourquoi edupymac ?

J'adore EduPython. Il est simple et facile à prendre en main, et pourtant il a tout ce
qu'il faut pour apprendre Python : un éditeur clair, une console, un débogueur, et les
bibliothèques du lycée déjà installées. On l'ouvre et on code, sans rien configurer.
Mais il ne fonctionne que sous Windows. edupymac l'apporte aux Mac à puce Apple, en
natif, pour que les élèves sur Mac aient le même outil que leur classe.

*Why: I love EduPython for its simplicity. It is easy to use, yet it has everything
needed to learn Python. It only runs on Windows, so edupymac brings it to Apple silicon
Macs, natively.*

## Installation

1. Download **`edupymac-<version>.dmg`** from the
   [latest release](https://github.com/William1307/edupymac/releases/latest).
2. Open the DMG and drag **edupymac** into **Applications**.
3. The first launch is blocked, because the app is not notarized by Apple.
   Open it once, then go to **Réglages Système → Confidentialité et sécurité** and click
   **Ouvrir quand même**. Or run this in Terminal:
   ```sh
   xattr -dr com.apple.quarantine /Applications/edupymac.app
   ```

You need a Mac with an Apple silicon chip (M1 or newer). Python is included, so there is
nothing else to install.

## What's inside

- **An editor**: Python syntax colours, completion as you type, call tips, code folding,
  search and replace, and the « Lycée / Python / Tortue » templates.
- **Run and debug**: Exécuter (⌘R), Déboguer (F9), step by step, breakpoints, Exécuter jusqu'au curseur,
  with the call stack, variables and watches panels. The text runs even before it is saved.
- **A Python console**: history, completion, and clickable error locations.
- **Batteries for the lycée**: `lycee`, numpy, matplotlib, scipy, sympy, pandas, Pillow,
  tkinter and turtle. Add other modules from Outils → Installation d'un nouveau module.
- **Tools**: DB Browser for SQLite and Jupyter, from the Outils menu.
- **Learning**: example programs and help for the `lycee` module.

## Develop

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run python -m edupymac   # launch the IDE
uv run pytest               # tests (run headless)
uv run ruff check . && uv run ruff format .
```

### Build the app

```sh
scripts/package_macos.sh    # → dist/edupymac-<version>.dmg
```

The script builds the app with [Briefcase](https://briefcase.readthedocs.io/). Students'
programs run on a second, standalone Python bundled in the app, because Briefcase's Python
has no tkinter (turtle). The app is ad-hoc signed, for Apple silicon only.

### Layout

- `src/edupymac/actions.py`: the French menu tree and its shortcuts, declared as data.
  Each action has a stable id, for example `window.commands["run"]`.
- `src/edupymac/main_window.py`: the main window, panels, toolbar and menu wiring.
- `src/edupymac/settings.py`: persistent settings (layout, font size, recent files).
- `docs/reference.md`: what EduPython does, the spec for behaviour and wording.

## Licence

GPL-3.0-or-later (see [`LICENSE`](LICENSE)), as required by PyQt6 and QScintilla.
The toolbar icons come from PyScripter's MIT-licensed Material set.

> edupymac is an independent project. It is not affiliated with EduPython
> (Vincent Maille) or PyScripter, whose ideas inspired it.
