# EduPython reference (Phase 0)

The checklist edupymac is measured against. It is built from EduPython's own
documentation, which was scraped on 2026-12-03 into `docs/edupython/` (see the README
there for sources and licences).

Status markers: ✅ confirmed from a screenshot or the docs · ❓ still to check on a real
Windows install.

## The project
- EduPython is PyScripter (Delphi, Windows-only), a portable Python, and preinstalled
  modules. It is maintained by Vincent Maille and grew out of the AmiensPython group
  (Académie d'Amiens).
- **Version 3.14 (Pi Day 2024) is announced as the final version.** The download and
  forum stay online, but development has stopped.
- The official answer for Mac/Linux is "use Wine", or `pip install lycee` in another
  Python distribution.

## Window layout ✅
Sources: `wiki/images/Debuggage_trucs_et_astuces_EduPython.png`, `wiki/images/Debug2.png`,
`local/screenshots/PRES02.png`, `PRES12.png`.

Checked on 2026-12-04 against EduPython 3 (PyScripter 3.6) running in a Windows VM.

| Area | Contents |
|---|---|
| Top | Menu bar, then one row of toolbars, icons only, each with a tooltip. Order: Nouveau, Ouvrir, Sauvegarder, Tout Sauvegarder · Imprimer · Couper, Copier, Coller · Annuler, Rétablir · Rechercher, Rechercher le Suivant, Remplacer, Rechercher dans les fichiers, résultats · À propos ‖ Exécuter · Déboguer, Exécuter jusqu'au curseur, three step buttons, Pause, Arrêter · point d'arrêt, effacer les points d'arrêt, Exécuter la sélection (green lightning) ‖ Parcourir en arrière/avant · Désindenter, Indenter · commentaire · Numéros de ligne, Zoom +/-, Césure, Caractères spéciaux ‖ Versions du Python, Styles, Mise en page ‖ reset layout (red/green arrows), Jupyter, SQLite Browser, Aide. The "Rechercher:" box is PyScripter's find bar, a second row shown by Rechercher… |
| Left | A narrow strip of auto-hidden panels: Explorateur de fichiers, **Explorateur de projets**, Explorateur de code (icons; the current one also shows its title vertically). Clicking one slides the panel out |
| Centre | The editor fills the window: line numbers on a slate gutter, a right edge at column 80, editor tabs (`module1 ×`) **under** the editor with list/previous/next/close buttons on the right |
| Bottom | One panel with a title bar (title, pin, ×) and tabs with icons **under** it: Pile d'appels, Variables, Surveillances, Points d'arrêts, Sorties, Messages, Console Python |
| Status bar | Python version (`Conda 3.7 (64bit)`), `Distant`, line:column (`3:1`), `Modifié`, `Insérer`, interpreter status light |

Dark style colours: chrome and gutter `#3a474e`, panel title bars `#2c353a`, editor and
console `#1f1f26`, comments `#c38e30`. The icons are PyScripter's "Material" set: black
shapes drawn light grey in the dark style.

Variables panel: a tree with columns *Name / Type / Value*, root nodes `globals` and
`locals`, and lists and dicts can be expanded.

## Menus ✅ (top level) / ❓ (items)
Top-level order: **Fichier · Edition · Rechercher · Affichage · Projet · Exécuter ·
Outils · Aide**.

Items known from the docs:
| Menu | Item | Shortcut |
|---|---|---|
| Fichier | Nouveau Fichier… (asks for a template: **Lycée / Python / Tortue**) | ❓ |
| Fichier | Ouvrir | ❓ |
| Affichage | Styles… (light/dark appearance) | |
| Affichage | Mise en page → Default (restore the layout) | |
| Affichage | Explorer → Surveillances | |
| Exécuter | Exécuter (run script) | **Ctrl+F9** |
| Exécuter | Arrêter (also a red ■ toolbar button, "un bouton qui peut sauver la vie") | **Ctrl+F2** |
| Exécuter | Exécuter la sélection de l'éditeur | **Ctrl+F7** |
| Exécuter | Déboguer, pas à pas… (PyScripter defaults: F9 debug, F7 into, F8 over, Shift+F8 out, F4 to cursor, F5 breakpoint) | ❓ |
| Outils | SQLite Database Browser | **Ctrl+B** |
| Outils | Jupyter (dialog: working folder + "Démarrer le serveur Jupyter" + "Installation") | |
| Outils | Installation d'un nouveau module (pip or conda; proxy setting) | |
| Outils | Options → Options de l'éditeur → Color Theme | |
| Outils | Outils → Réinitialiser (reset everything) | |
| Toolbar | Double green/red arrow: reset the layout at next start | |

The Projet menu is inherited from PyScripter. edupymac uses PyScripter's items and their
French wording (from its translation): Nouveau projet, Ouvrir un projet..., Projets
Récents, Sauvegarder le projet, Sauvegarder le projet sous..., Explorateur de projets.
The explorer shows the project (« Sans nom » until saved) with Fichiers and Exécuter les
Configurations. Not confirmed in EduPython itself ❓. edupymac saves projects as JSON
`.edupyproj` files, not PyScripter's `.psproj`, so the two cannot open each other's.

## Editor behaviour ✅
- New file templates begin with `# Créé par <utilisateur>, le <jj/mm/aaaa> en Python 3.x`,
  then `from lycee import *` for the Lycée template.
- After `:`, Enter auto-indents. Tab / Shift+Tab indent and unindent a selection.
  Triple quotes are used to comment out several lines.
- **Tab** completes. The completion popup shows the docstring beside it (e.g.
  `import random`). Completion and tooltips for lycee require `from lycee import *`,
  written exactly like that.
- **Ctrl + mouse wheel** zooms the editor and the console.
- The default theme is dark ("pour protéger les yeux"), with a light theme for projectors.

## Running and the console ✅
- Code runs in a separate process. The console prints
  `*** Console de processus distant Réinitialisée ***` when the interpreter restarts.
- `>>>` prompt. **↑ recalls previous commands.** Blocks can be copied and pasted to and
  from the console. Variables from the last run stay usable.
- **`demande()` / `input()` open a small modal dialog** titled "Python input", with the
  prompt, a text field, and OK / Cancel buttons. They do not read from the console.
- matplotlib figures (2D and 3D) and turtle open in **separate windows**, with the
  standard matplotlib toolbar.
- If you run while a program is already running, a dialog asks whether to stop it.
- Errors: the debugger stops on the error line (`wiki/images/Debug1.png`).

## Debugging ✅
1. Click in the margin to set a breakpoint (red dot).
2. Start the debugger. It stops at the first breakpoint, and the current line is highlighted.
3. Step through the code. Variables update live, and watches show expressions such as `2*k`.
4. The console stays usable during debugging.

## Bundled packages (EduPython 3.0) ✅
Python 3.7.6 · PyScripter 3.6.3 · SQLite Database Browser 3.11.2 · Jupyter Notebook ·
lycee · numpy 1.18.3 · scipy 1.4.1 · matplotlib 3.1.3 · sympy 1.5.1 · Pillow 7.0.0 ·
OpenCV 4.2.0 · pyserial 2.7 · sqlite3 · mysql connector 8.0.13 · pandas 1.0.3 ·
pygame 1.9.4 · pyknon (music) · nanpy (Arduino) · folium (maps) · scikit-learn ·
PyOpenGL (3D, see wiki). Version 3.14 probably updated these; ❓ check `pip list`.

## Example programs
82 teacher-written programs (from `edupython.tuxfamily.org/sources/view.php?code=…`)
are in `docs/edupython/local/examples/`, with `examples.json` (code → French title). They
are the source for the **Exemples** menu. Licence ❓: ask the authors before
redistributing them publicly.

## Still to check on a real install ❓
- Every menu item and its shortcut (screenshot each menu)
- The exact "Nouveau Fichier…" template dialog
- `pip list` from EduPython 3.14
- Whether EduPython changes PyScripter's Projet menu items
