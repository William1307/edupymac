"""Declarative description of the French menu tree, modelled on EduPython/PyScripter.

Each action has a stable id (``"run"``, ``"save"``...) so later phases can connect
behaviour with ``window.commands["run"].triggered.connect(...)``.

Shortcut notes (Qt on macOS): ``Ctrl`` means the Cmd key, ``Meta`` means Control.
The first shortcut is EduPython's own (its Windows Ctrl becomes Cmd). A Mac-style
alternate follows where one exists. docs/reference.md records what is confirmed.
"""

from dataclasses import dataclass, field

from PyQt6.QtGui import QAction, QKeySequence

SK = QKeySequence.StandardKey
Shortcut = str | QKeySequence.StandardKey


@dataclass(frozen=True)
class ActionSpec:
    id: str
    text: str
    shortcuts: tuple[Shortcut, ...] = ()
    role: QAction.MenuRole = QAction.MenuRole.NoRole
    tip: str = ""


@dataclass(frozen=True)
class SubMenuSpec:
    id: str
    title: str
    items: tuple["MenuItem", ...] = ()


@dataclass(frozen=True)
class MenuSpec:
    id: str
    title: str
    items: tuple["MenuItem", ...] = field(default_factory=tuple)


SEPARATOR = None
MenuItem = ActionSpec | SubMenuSpec | None

R = QAction.MenuRole

MENUS: tuple[MenuSpec, ...] = (
    MenuSpec(
        "file",
        "&Fichier",
        (
            # EduPython: "Nouveau Fichier..." asks for a template (Lycée / Python / Tortue).
            ActionSpec("new", "&Nouveau fichier…", (SK.New,)),
            ActionSpec("open", "&Ouvrir…", (SK.Open,)),
            SubMenuSpec("recent", "Fichiers &récents"),
            SEPARATOR,
            ActionSpec("save", "&Enregistrer", (SK.Save,)),
            ActionSpec("save_as", "Enregistrer &sous…", (SK.SaveAs,)),
            ActionSpec("save_all", "&Tout enregistrer", ("Ctrl+Alt+S",)),
            SEPARATOR,
            ActionSpec("close", "&Fermer", (SK.Close,)),
            ActionSpec("close_all", "Tout fer&mer", ("Ctrl+Shift+W",)),
            SEPARATOR,
            ActionSpec("print", "&Imprimer…", (SK.Print,)),
            SEPARATOR,
            ActionSpec("quit", "&Quitter", (SK.Quit,), R.QuitRole),
        ),
    ),
    MenuSpec(
        "edit",
        "&Edition",  # spelled without accent, as in EduPython
        (
            ActionSpec("undo", "&Annuler", (SK.Undo,)),
            ActionSpec("redo", "&Rétablir", (SK.Redo,)),
            SEPARATOR,
            ActionSpec("cut", "Co&uper", (SK.Cut,)),
            ActionSpec("copy", "&Copier", (SK.Copy,)),
            ActionSpec("paste", "C&oller", (SK.Paste,)),
            ActionSpec("select_all", "&Tout sélectionner", (SK.SelectAll,)),
            SEPARATOR,
            ActionSpec("toggle_comment", "Commenter / décommenter", ("Ctrl+/",)),
            # Tab / Shift+Tab also indent a selection inside the editor (phase 2).
            ActionSpec("indent", "&Indenter", ("Ctrl+]",)),
            ActionSpec("dedent", "&Désindenter", ("Ctrl+[",)),
        ),
    ),
    MenuSpec(
        "search",
        "&Rechercher",
        (
            ActionSpec("find", "&Rechercher…", (SK.Find,)),
            ActionSpec("find_next", "Rechercher le &suivant", (SK.FindNext,)),
            ActionSpec("find_previous", "Rechercher le &précédent", (SK.FindPrevious,)),
            ActionSpec("replace", "R&emplacer…", ("Ctrl+Alt+F",)),
            SEPARATOR,
            ActionSpec("goto_line", "&Aller à la ligne…", ("Ctrl+L",)),
        ),
    ),
    # MainWindow adds the panel toggles at the top of this menu, from its docks.
    MenuSpec(
        "view",
        "&Affichage",
        (
            ActionSpec("zoom_in", "&Agrandir le texte", (SK.ZoomIn, "Ctrl+=")),
            ActionSpec("zoom_out", "&Réduire le texte", (SK.ZoomOut,)),
            ActionSpec("zoom_reset", "&Taille normale", ("Ctrl+0",)),
            SEPARATOR,
            ActionSpec("styles", "&Styles…"),
            SubMenuSpec(
                "layout",
                "&Mise en page",
                (
                    ActionSpec(
                        "reset_layout", "Par &défaut", tip="Rétablir la disposition par défaut"
                    ),
                ),
            ),
        ),
    ),
    # Inherited from PyScripter. Its exact items are still to check (docs/reference.md).
    MenuSpec(
        "project",
        "&Projet",
        (
            ActionSpec("project_new", "&Nouveau projet"),
            ActionSpec("project_open", "&Ouvrir un projet…"),
            ActionSpec("project_save", "&Enregistrer le projet"),
            ActionSpec("project_save_as", "Enregistrer le projet &sous…"),
        ),
    ),
    # EduPython shortcuts (Windows Ctrl = Cmd here): Ctrl+F9 run, Ctrl+F7 run selection,
    # Ctrl+F2 stop. Mac-style alternates (Cmd+R, Cmd+.) come second. Debug keys are
    # PyScripter defaults, still to confirm against EduPython.
    MenuSpec(
        "run",
        "E&xécuter",
        (
            ActionSpec("run", "&Exécuter", ("Ctrl+F9", "Ctrl+R"), tip="Exécuter le script courant"),
            ActionSpec(
                "run_selection",
                "Exécuter la &sélection",
                ("Ctrl+F7", "Ctrl+Shift+Return"),
                tip="Exécuter la sélection de l'éditeur dans la console",
            ),
            ActionSpec("stop", "&Arrêter", ("Ctrl+F2", "Ctrl+.")),
            ActionSpec("restart", "&Réinitialiser l'interpréteur", ("Ctrl+Shift+R",)),
            SEPARATOR,
            ActionSpec("debug", "&Déboguer", ("F9",)),
            ActionSpec("step_into", "Pas à pas &détaillé", ("F7",)),
            ActionSpec("step_over", "Pas à pas &principal", ("F8",)),
            ActionSpec("step_out", "Sortir de la &fonction", ("Shift+F8",)),
            ActionSpec("run_to_cursor", "Exécuter jusqu'au &curseur", ("F4",)),
            SEPARATOR,
            ActionSpec("toggle_breakpoint", "&Basculer le point d'arrêt", ("F5",)),
            ActionSpec("clear_breakpoints", "&Effacer tous les points d'arrêt"),
        ),
    ),
    MenuSpec(
        "tools",
        "&Outils",
        (
            ActionSpec("sqlite_browser", "&SQLite Database Browser", ("Ctrl+B",)),
            ActionSpec("jupyter", "&Jupyter…"),
            ActionSpec("install_module", "&Installation d'un nouveau module…"),
            SEPARATOR,
            ActionSpec("preferences", "&Options…", (SK.Preferences,), R.PreferencesRole),
            ActionSpec("reset_all", "&Réinitialiser edupymac…"),
        ),
    ),
    MenuSpec(
        "help",
        "Ai&de",
        (
            ActionSpec("help_lycee", "Aide du module &lycee"),
            ActionSpec("help_python", "Documentation &Python"),
            SubMenuSpec("examples", "&Exemples"),
            SEPARATOR,
            ActionSpec("about", "À &propos d'edupymac", role=R.AboutRole),
        ),
    ),
)


def iter_actions(items: tuple[MenuItem, ...] | None = None):
    """Yield every ActionSpec in the menu tree, depth first."""
    if items is None:
        for menu in MENUS:
            yield from iter_actions(menu.items)
        return
    for item in items:
        if isinstance(item, ActionSpec):
            yield item
        elif isinstance(item, SubMenuSpec):
            yield from iter_actions(item.items)
