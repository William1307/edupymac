"""Declarative description of the French menu tree, modelled on EduPython/PyScripter.

Each action has a stable id (``"run"``, ``"save"``...) so later phases can connect
behaviour with ``window.commands["run"].triggered.connect(...)``.

Shortcut notes (Qt on macOS): ``Ctrl`` means the Cmd key, ``Meta`` means Control.
The first shortcut is EduPython's own (its Windows Ctrl becomes Cmd). A Mac-style
alternate follows where one exists. docs/reference.md records what is confirmed.

Tooltips (``tip``) are EduPython's: the short hints of PyScripter's French translation,
which the EduPython team wrote.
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
    tip: str = ""  # tooltip, EduPython's wording (PyScripter's French hints)
    checkable: bool = False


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
            # Ctrl+N opens a new module at once, as in PyScripter; "Nouveau fichier…" asks
            # for a template (Lycée / Python / Tortue).
            ActionSpec(
                "new_module", "Nouveau &module Python", (SK.New,), tip="Nouveau module Python"
            ),
            ActionSpec("new", "&Nouveau fichier…", ("Ctrl+Shift+N",), tip="Nouveau fichier"),
            ActionSpec("open", "&Ouvrir…", (SK.Open,), tip="Ouvrir"),
            SubMenuSpec("recent", "Fichiers &récents"),
            SEPARATOR,
            ActionSpec("save", "&Enregistrer", (SK.Save,), tip="Sauvegarder"),
            ActionSpec("save_as", "Enregistrer &sous…", (SK.SaveAs,)),
            ActionSpec("save_all", "&Tout enregistrer", ("Ctrl+Alt+S",), tip="Tout Sauvegarder"),
            SEPARATOR,
            ActionSpec("close", "&Fermer", (SK.Close,)),
            ActionSpec("close_all", "Tout fer&mer", ("Ctrl+Shift+W",)),
            SEPARATOR,
            ActionSpec("print", "&Imprimer…", (SK.Print,), tip="Imprimer"),
            SEPARATOR,
            ActionSpec("quit", "&Quitter", (SK.Quit,), R.QuitRole),
        ),
    ),
    MenuSpec(
        "edit",
        "&Edition",  # spelled without accent, as in EduPython
        (
            ActionSpec("undo", "&Annuler", (SK.Undo,), tip="Annuler"),
            ActionSpec("redo", "&Refaire", (SK.Redo,), tip="Rétablir"),
            SEPARATOR,
            ActionSpec("cut", "Co&uper", (SK.Cut,), tip="Couper"),
            ActionSpec("copy", "&Copier", (SK.Copy,), tip="Copier"),
            ActionSpec("paste", "C&oller", (SK.Paste,), tip="Coller"),
            ActionSpec("select_all", "&Tout Sélectionner", (SK.SelectAll,)),
            SEPARATOR,
            ActionSpec(
                "toggle_comment",
                "Commenter / décommenter",
                ("Ctrl+/",),
                tip="Commenter/Décommenter un bloc de code",
            ),
            # Tab / Shift+Tab also indent a selection inside the editor (phase 2).
            ActionSpec("indent", "&Indenter", ("Ctrl+]",), tip="Indenter un bloc"),
            ActionSpec("dedent", "&Désindenter", ("Ctrl+[",), tip="Désindenter"),
        ),
    ),
    MenuSpec(
        "search",
        "&Rechercher",
        (
            ActionSpec("find", "&Rechercher:", (SK.Find,), tip="Rechercher"),
            ActionSpec(
                "find_next",
                "Rechercher le &Suivant",
                (SK.FindNext,),
                tip="Rechercher le Suivant",
            ),
            ActionSpec("find_previous", "Rechercher le &Précédent", (SK.FindPrevious,)),
            # EduPython's Ctrl+H would be Cmd+H, which hides the app on macOS.
            ActionSpec("replace", "R&emplacer", ("Ctrl+Alt+F",), tip="Remplacer"),
            ActionSpec(
                "find_in_files",
                "Rechercher dans les f&ichiers…",
                ("Ctrl+Shift+F",),
                tip="Rechercher dans les fichiers",
            ),
            ActionSpec(
                "find_results",
                "Résultats de la recherc&he",
                tip="Activer la fenêtre Chercher dans la Liste de Fichiers",
            ),
            SEPARATOR,
            ActionSpec("goto_line", "&Aller à la ligne…", ("Ctrl+L",)),
            ActionSpec(
                "browse_back", "Parcourir en &arrière", ("Alt+Left",), tip="Parcourir en arrière"
            ),
            ActionSpec(
                "browse_forward", "Parcourir en a&vant", ("Alt+Right",), tip="Parcourir en avant"
            ),
        ),
    ),
    # MainWindow adds the panel toggles at the top of this menu, from its docks.
    MenuSpec(
        "view",
        "&Affichage",
        (
            # EduPython's Ctrl+Tab would be Cmd+Tab (the app switcher): Control+Tab here.
            ActionSpec("next_editor", "Editeur &Suivant", ("Meta+Tab",)),
            ActionSpec("previous_editor", "Editeur &Précédent", ("Meta+Shift+Tab",)),
            SEPARATOR,
            ActionSpec(
                "zoom_in",
                "&Zoom +",
                (SK.ZoomIn, "Ctrl+="),
                tip="Augmenter la taille de police de l'éditeur",
            ),
            ActionSpec(
                "zoom_out",
                "Zoom &-",
                (SK.ZoomOut,),
                tip="Diminuer la taille de police de l'éditeur",
            ),
            ActionSpec("zoom_reset", "&Taille normale", ("Ctrl+0",)),
            SEPARATOR,
            ActionSpec(
                "line_numbers",
                "Numéros de lig&ne",
                tip="Afficher/Cacher les numéros de ligne",
                checkable=True,
            ),
            ActionSpec("word_wrap", "Cés&ure", tip="Césure", checkable=True),
            ActionSpec(
                "special_chars",
                "Cara&ctères spéciaux",
                tip="Afficher/Cacher les caractères spéciaux",
                checkable=True,
            ),
            SEPARATOR,
            ActionSpec("styles", "&Styles…", tip="Choisit un style"),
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
    # EduPython's Projet menu (PyScripter's, with its French wording).
    MenuSpec(
        "project",
        "&Projet",
        (
            ActionSpec("new_project", "&Nouveau projet", tip="Démarrer un nouveau projet"),
            ActionSpec("open_project", "&Ouvrir un projet", tip="Ouvrir un projet"),
            SubMenuSpec("recent_projects", "&Projets Récents"),
            SEPARATOR,
            ActionSpec("save_project", "&Sauvegarder le projet", tip="Sauvegarder le projet"),
            ActionSpec(
                "save_project_as",
                "Sauvegarder le projet &sous...",
                tip="Sauvegarder le projet sous un nom différent",
            ),
            SEPARATOR,
            ActionSpec(
                "project_explorer",
                "&Explorateur de projets",
                ("Ctrl+Alt+P",),
                tip="Activer la fenêtre de l'Explorateur de Projets",
            ),
        ),
    ),
    # EduPython shortcuts (Windows Ctrl = Cmd here): Ctrl+F9 run, Ctrl+F7 run selection,
    # Ctrl+F2 stop. Mac-style alternates (Cmd+R, Cmd+.) come second. Debug keys are
    # PyScripter defaults, still to confirm against EduPython.
    MenuSpec(
        "run",
        "E&xécuter",
        (
            ActionSpec("check_syntax", "&Vérifier la syntaxe", tip="Vérifier la syntaxe"),
            SEPARATOR,
            ActionSpec("run", "&Exécuter", ("Ctrl+F9", "Ctrl+R"), tip="Exécuter"),
            ActionSpec(
                "run_selection",
                "Exécuter la &sélection",
                ("Ctrl+F7", "Ctrl+Shift+Return"),
                tip="Exécuter la sélection de l'éditeur",
            ),
            ActionSpec("stop", "&Arrêter", ("Ctrl+F2", "Ctrl+."), tip="Arrêter"),
            ActionSpec("restart", "&Réinitialiser l'interpréteur", ("Ctrl+Shift+R",)),
            ActionSpec("python_versions", "&Versions du Python", tip="Versions du Python"),
            SEPARATOR,
            ActionSpec("debug", "&Débugger", ("F9",), tip="Déboguer"),
            ActionSpec(
                "run_to_cursor",
                "Exécuter jusqu'au &curseur",
                ("F4",),
                tip="Exécuter jusqu'au curseur",
            ),
            ActionSpec(
                "step_into",
                "&Aller à l'étape suivante",
                ("F7",),
                tip="Avancer dans la sous-routine",
            ),
            ActionSpec(
                "step_over",
                "&Sauter l'étape suivante",
                ("F8",),
                tip="Avancer au prochain appel de fonction",
            ),
            ActionSpec(
                "step_out",
                "&Etape Suivante",
                ("Shift+F8",),
                tip="Avancer pour sortir de la sous-routine",
            ),
            ActionSpec("pause", "&Pause", tip="Mettre en pause le programme en cours d'exécution"),
            SEPARATOR,
            ActionSpec(
                "toggle_breakpoint",
                "A&ttacher en point d'arrêt",
                ("F5",),
                tip="Activer/Désactiver le point d'arrêt",
            ),
            ActionSpec(
                "clear_breakpoints",
                "&Effacer tous les points d'arrêts",
                tip="Effacer tous les points d'arrêt",
            ),
            ActionSpec(
                "add_watch",
                "Ajouter un point de s&urveillance à la position du curseur",
                tip="Ajouter un point de surveillance à la position du curseur",
            ),
        ),
    ),
    MenuSpec(
        "tools",
        "&Outils",
        (
            ActionSpec("sqlite_browser", "&SQLite Database Browser", ("Ctrl+B",)),
            ActionSpec("jupyter", "&Jupyter…", tip="Jupyter"),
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
            ActionSpec("help_lycee", "Aide du module &lycee", tip="Aide"),
            ActionSpec("help_python", "&Manuel Python"),
            SubMenuSpec("examples", "&Exemples"),
            SEPARATOR,
            ActionSpec("about", "À &propos d'edupymac", role=R.AboutRole, tip="À propos de"),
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
