"""Main window: editor area in the centre, dockable panels around it, French menus.

The default layout follows EduPython (see docs/reference.md):
- left column: Explorateur de fichiers above; Explorateur de code and Messages tabbed below
- bottom, full width: Console Python, Variables, Sorties tabs (plus Pile d'appels, hidden)
- Surveillances (watches) is a floating window, hidden until asked for
- a status bar with cursor position, modified flag, insert mode and interpreter light
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import (
    QAction,
    QCloseEvent,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QKeySequence,
    QPalette,
)
from PyQt6.QtWidgets import (
    QDockWidget,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QToolBar,
    QWidget,
)

from edupymac import APP_NAME, __version__
from edupymac.actions import MENUS, ActionSpec, MenuItem, SubMenuSpec
from edupymac.completion import CompletionEngine, ConsoleCompleter, EditorCompleter
from edupymac.console import ConsoleWidget
from edupymac.debugview import CallStackPanel, WatchesPanel
from edupymac.editor import EditorTabs
from edupymac.panels import FileExplorer, OutlinePanel, VariablesPanel
from edupymac.settings import DEFAULT_FONT_SIZE, Settings
from edupymac.tools import OutputPanel

PYTHON_DOCS_URL = "https://docs.python.org/fr/3/"
NOT_YET = "Bientôt disponible"

Area = Qt.DockWidgetArea


@dataclass(frozen=True)
class DockSpec:
    name: str
    title: str
    placeholder: str
    visible: bool = True
    floating: bool = False


DOCKS: tuple[DockSpec, ...] = (
    DockSpec(
        "files", "Explorateur de fichiers", "Les fichiers du dossier courant apparaîtront ici."
    ),
    DockSpec(
        "outline", "Explorateur de code", "Imports, variables globales et fonctions du fichier."
    ),
    DockSpec("messages", "Messages", "Les messages d'erreur et de recherche apparaîtront ici."),
    DockSpec(
        "console", "Console Python", "L'interpréteur Python arrive dans une prochaine version."
    ),
    DockSpec("variables", "Variables", "Les variables (globals, locals) apparaîtront ici."),
    DockSpec("output", "Sorties", "La sortie des outils externes apparaîtra ici."),
    DockSpec(
        "callstack", "Pile d'appels", "La pile d'appels apparaîtra pendant le débogage.", False
    ),
    DockSpec(
        "watches", "Surveillances", "Expressions à surveiller pendant le débogage.", False, True
    ),
)

TOOLBAR_ACTIONS: tuple[str | None, ...] = (
    "new",
    "open",
    "save",
    None,
    "run",
    "run_selection",
    "stop",
    "restart",
    None,
    "debug",
    None,
    "reset_layout",
)
# Standard Qt icons are placeholders until edupymac has its own icon set.
TOOLBAR_ICONS: dict[str, QStyle.StandardPixmap] = {
    "new": QStyle.StandardPixmap.SP_FileIcon,
    "open": QStyle.StandardPixmap.SP_DialogOpenButton,
    "save": QStyle.StandardPixmap.SP_DialogSaveButton,
    "run": QStyle.StandardPixmap.SP_MediaPlay,
    "run_selection": QStyle.StandardPixmap.SP_ArrowForward,
    "stop": QStyle.StandardPixmap.SP_MediaStop,
    "restart": QStyle.StandardPixmap.SP_BrowserReload,
    "debug": QStyle.StandardPixmap.SP_MediaSkipForward,
    "reset_layout": QStyle.StandardPixmap.SP_DialogResetButton,
}
# Short labels shown under the toolbar icons (the menus keep the full text).
TOOLBAR_LABELS: dict[str, str] = {
    "new": "Nouveau",
    "open": "Ouvrir",
    "save": "Enregistrer",
    "run": "Exécuter",
    "run_selection": "Sélection",
    "stop": "Arrêter",
    "restart": "Réinitialiser",
    "debug": "Déboguer",
    "reset_layout": "Disposition",
}

ENGINE_COLOURS = {
    "inactive": "#8e8e93",
    "ready": "#34c759",
    "busy": "#ffcc00",
    "paused": "#0a84ff",
    "error": "#ff3b30",
}


def monospace_font(size: int) -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    if sys.platform == "darwin":
        font.setFamily("Menlo")
    font.setPointSize(size)
    return font


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: Settings | None = None,
        parent: QWidget | None = None,
        confirm_discard: Callable[[str], str] | None = None,
    ):
        super().__init__(parent)
        self.settings = settings if settings is not None else Settings(parent=self)
        self._confirm_discard = confirm_discard
        self.commands: dict[str, QAction] = {}
        self.menus: dict[str, QMenu] = {}
        self.docks: dict[str, QDockWidget] = {}
        self._watches_placed = False

        self.setWindowTitle(APP_NAME)
        self.setUnifiedTitleAndToolBarOnMac(True)
        self.setDockNestingEnabled(True)
        # The bottom panels span the full window width, as in EduPython.
        self.setCorner(Qt.Corner.BottomLeftCorner, Area.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Area.BottomDockWidgetArea)
        self.resize(1200, 800)

        self._build_central()
        self._build_docks()
        self._build_menus()
        self._build_toolbar()
        self._build_status_bar()
        self._add_view_toggles()
        self._connect_window_actions()

        # Imported here: the controllers import this module for type hints.
        from edupymac.debugging import DebugController
        from edupymac.editing import EditingController
        from edupymac.extras import ExtrasController
        from edupymac.running import RunController

        # jedi completion: one engine (worker thread) shared by the editors and the console.
        self.completion_engine = CompletionEngine(self)
        self.editor_completer = EditorCompleter(self.completion_engine, self)
        self.console_completer = ConsoleCompleter(self.completion_engine, self)
        self.console_completer.attach(self.console)

        self.editing = EditingController(self)
        self.running = RunController(self)
        self.extras = ExtrasController(self)
        self.debugging = DebugController(self)
        self.running.client.variables_changed.connect(self.console_completer.set_namespace)
        self._mark_unimplemented_actions()

        self.settings.font_size_changed.connect(self._apply_font_size)
        self.settings.recent_files_changed.connect(self._rebuild_recent_menu)
        self._apply_font_size(self.settings.font_size())
        self._rebuild_recent_menu()

        self._default_state = self.saveState()
        self._restore_layout()

    # --- construction --------------------------------------------------
    def _build_central(self) -> None:
        self.central = QStackedWidget(self)
        welcome = QLabel(
            "<h2>Bienvenue dans edupymac</h2>"
            "<p>Un environnement Python simple pour apprendre à programmer.</p>"
            "<p><b>Fichier → Nouveau fichier…</b> (⌘N) ou <b>Ouvrir…</b> (⌘O)</p>"
        )
        welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        welcome.setObjectName("welcome")
        # Paint with the system Base/Text colours so it stays readable in dark mode.
        welcome.setAutoFillBackground(True)
        welcome.setBackgroundRole(QPalette.ColorRole.Base)
        welcome.setForegroundRole(QPalette.ColorRole.Text)
        self.welcome = welcome
        self.editor_tabs = EditorTabs(self, confirm_discard=self._confirm_discard)
        self.editor_tabs.setObjectName("editor_tabs")
        self.central.addWidget(welcome)
        self.central.addWidget(self.editor_tabs)
        self.editor_tabs.current_editor_changed.connect(self._update_central)
        self.setCentralWidget(self.central)

    def _update_central(self, *_args) -> None:
        """Show the welcome page when no document is open, the editor tabs otherwise."""
        has_tabs = self.editor_tabs.count() > 0
        self.central.setCurrentWidget(self.editor_tabs if has_tabs else self.welcome)

    def _make_dock(self, spec: DockSpec) -> QDockWidget:
        dock = QDockWidget(spec.title, self)
        dock.setObjectName(f"dock_{spec.name}")
        content = self._panel_widget(spec.name)
        if content is None:  # panels that arrive in later phases
            placeholder = QPlainTextEdit(dock)
            placeholder.setReadOnly(True)
            placeholder.setPlaceholderText(spec.placeholder)
            placeholder.setObjectName(f"{spec.name}_placeholder")
            content = placeholder
        dock.setWidget(content)
        self.docks[spec.name] = dock
        return dock

    def _panel_widget(self, name: str) -> QWidget | None:
        if name == "files":
            self.file_explorer = FileExplorer()
            return self.file_explorer
        if name == "outline":
            self.outline = OutlinePanel()
            return self.outline
        if name == "variables":
            self.variables = VariablesPanel()
            return self.variables
        if name == "console":
            self.console = ConsoleWidget()
            return self.console
        if name == "callstack":
            self.callstack = CallStackPanel()
            return self.callstack
        if name == "watches":
            self.watches = WatchesPanel()
            return self.watches
        if name == "output":
            self.output_panel = OutputPanel()
            return self.output_panel
        return None

    def _build_docks(self) -> None:
        for spec in DOCKS:
            self._make_dock(spec)
        d = self.docks

        # Left column: file explorer above, code explorer + messages tabbed below.
        self.addDockWidget(Area.LeftDockWidgetArea, d["files"])
        self.splitDockWidget(d["files"], d["outline"], Qt.Orientation.Vertical)
        self.tabifyDockWidget(d["outline"], d["messages"])
        d["outline"].raise_()

        # Bottom row, full width: console first, as in EduPython.
        self.addDockWidget(Area.BottomDockWidgetArea, d["console"])
        for name in ("variables", "output", "callstack"):
            self.tabifyDockWidget(d["console"], d[name])
        d["console"].raise_()

        # Watches: a floating window next to the editor, shown on demand.
        self.addDockWidget(Area.RightDockWidgetArea, d["watches"])
        d["watches"].setFloating(True)
        d["watches"].resize(320, 220)
        d["watches"].visibilityChanged.connect(self._place_watches)

        for spec in DOCKS:
            if not spec.visible:
                d[spec.name].hide()

        self.resizeDocks([d["files"]], [250], Qt.Orientation.Horizontal)
        self.resizeDocks([d["files"], d["outline"]], [300, 260], Qt.Orientation.Vertical)
        self.resizeDocks([d["console"]], [220], Qt.Orientation.Vertical)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        for spec in MENUS:
            menu = bar.addMenu(spec.title)
            menu.setObjectName(f"menu_{spec.id}")
            self.menus[spec.id] = menu
            self._fill_menu(menu, spec.items)

    def _fill_menu(self, menu: QMenu, items: tuple[MenuItem, ...]) -> None:
        for item in items:
            if item is None:
                menu.addSeparator()
            elif isinstance(item, SubMenuSpec):
                sub = menu.addMenu(item.title)
                sub.setObjectName(f"menu_{item.id}")
                self.menus[item.id] = sub
                self._fill_menu(sub, item.items)
            else:
                menu.addAction(self._make_action(item))

    def _make_action(self, spec: ActionSpec) -> QAction:
        action = QAction(spec.text, self)
        action.setObjectName(f"action_{spec.id}")
        action.setMenuRole(spec.role)
        if spec.shortcuts:
            action.setShortcuts([QKeySequence(s) for s in spec.shortcuts])
        tip = spec.tip or spec.text.replace("&", "").rstrip("…")
        action.setToolTip(tip)
        action.setStatusTip(tip)
        # Disabled until something connects it; see _mark_unimplemented_actions.
        action.setEnabled(False)
        self.commands[spec.id] = action
        return action

    def _build_toolbar(self) -> None:
        self.toolbar = QToolBar("Barre d'outils", self)
        self.toolbar.setObjectName("main_toolbar")
        self.toolbar.setIconSize(QSize(20, 20))
        self.toolbar.setMovable(False)
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        style = self.style()
        for action_id in TOOLBAR_ACTIONS:
            if action_id is None:
                self.toolbar.addSeparator()
                continue
            action = self.commands[action_id]
            if action_id in TOOLBAR_ICONS and style is not None:
                action.setIcon(style.standardIcon(TOOLBAR_ICONS[action_id]))
            action.setIconText(TOOLBAR_LABELS.get(action_id, action.text().replace("&", "")))
            self.toolbar.addAction(action)

        # EduPython's "Rechercher:" box; EditingController wires it to the editor.
        spacer = QWidget(self.toolbar)
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.toolbar.addWidget(spacer)
        self.search_box = QLineEdit(self.toolbar)
        self.search_box.setObjectName("toolbar_search")
        self.search_box.setPlaceholderText("Rechercher")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.setFixedWidth(200)
        self.search_box.setEnabled(False)
        self.toolbar.addWidget(self.search_box)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

    def _build_status_bar(self) -> None:
        bar = self.statusBar()
        self.status_position = QLabel("1: 1")
        self.status_modified = QLabel("")
        self.status_mode = QLabel("Insérer")
        self.status_engine = QLabel("●")
        for label in (self.status_position, self.status_modified, self.status_mode):
            label.setMinimumWidth(70)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (
            self.status_position,
            self.status_modified,
            self.status_mode,
            self.status_engine,
        ):
            bar.addPermanentWidget(widget)
        self.set_engine_state("inactive")
        bar.showMessage("Prêt")

    def _add_view_toggles(self) -> None:
        view = self.menus["view"]
        first = view.actions()[0]
        for spec in DOCKS:
            toggle = self.docks[spec.name].toggleViewAction()
            toggle.setObjectName(f"action_show_{spec.name}")
            view.insertAction(first, toggle)
        toolbar_toggle = self.toolbar.toggleViewAction()
        toolbar_toggle.setObjectName("action_show_toolbar")
        view.insertAction(first, toolbar_toggle)
        view.insertSeparator(first)

    def _connect_window_actions(self) -> None:
        connections = {
            "quit": self.close,
            "zoom_in": lambda: self.settings.set_font_size(self.settings.font_size() + 1),
            "zoom_out": lambda: self.settings.set_font_size(self.settings.font_size() - 1),
            "zoom_reset": lambda: self.settings.set_font_size(DEFAULT_FONT_SIZE),
            "reset_layout": self.reset_layout,
            "reset_all": self.reset_all,
            "help_python": lambda: QDesktopServices.openUrl(QUrl(PYTHON_DOCS_URL)),
            "about": self.show_about,
        }
        for action_id, slot in connections.items():
            action = self.commands[action_id]
            action.setEnabled(True)
            action.setProperty("implemented", True)
            action.triggered.connect(slot)

    def _mark_unimplemented_actions(self) -> None:
        """Actions no controller has claimed stay disabled, with a "coming soon" tooltip."""
        for action in self.commands.values():
            if not action.property("implemented"):
                action.setEnabled(False)
                action.setToolTip(f"{action.toolTip()} ({NOT_YET.lower()})")

    # --- dynamic submenus ----------------------------------------------
    def _rebuild_recent_menu(self) -> None:
        menu = self.menus["recent"]
        menu.clear()
        files = self.settings.recent_files()
        if not files:
            empty = menu.addAction("(aucun fichier récent)")
            empty.setEnabled(False)
            return
        for path in files:
            menu.addAction(path, lambda p=path: self.open_path(p))
        menu.addSeparator()
        menu.addAction("Effacer la liste", self.settings.clear_recent_files)

    def set_engine_state(self, state: str) -> None:
        """Colour the interpreter light: inactive, ready, busy, paused or error."""
        labels = {
            "inactive": "inactif",
            "ready": "prêt",
            "busy": "en cours",
            "paused": "en pause (débogage)",
            "error": "erreur",
        }
        self.status_engine.setStyleSheet(f"color: {ENGINE_COLOURS[state]}; font-size: 14px;")
        self.status_engine.setToolTip(f"Interpréteur Python : {labels[state]}")
        self.status_engine.setProperty("state", state)

    def _place_watches(self, visible: bool) -> None:
        """The first time Surveillances is shown, put it at the top right of the editor."""
        dock = self.docks["watches"]
        if not visible or not dock.isFloating() or self._watches_placed:
            return
        self._watches_placed = True
        corner = self.centralWidget().mapToGlobal(self.centralWidget().rect().topRight())
        dock.move(corner.x() - dock.width() - 20, corner.y() + 40)

    def open_path(self, path: str) -> None:
        """Open a file in the editor (used by recent files; see EditingController)."""
        self.editing.open_path(path)

    def _apply_font_size(self, size: int) -> None:
        """The editors and the console follow the zoom; panels keep a readable size."""
        for editor in self.editor_tabs.editors():
            editor.set_font_size(size)
        self.console.set_font_size(size)
        font = monospace_font(size)
        for name in ("messages", "output", "callstack", "watches"):
            widget = self.docks[name].widget()
            if widget is not None:
                widget.setFont(font)

    def _restore_layout(self) -> None:
        geometry = self.settings.window_geometry()
        if geometry is not None:
            self.restoreGeometry(geometry)
        state = self.settings.window_state()
        if state is not None:
            self.restoreState(state)

    def reset_layout(self) -> None:
        """Affichage → Mise en page → Par défaut."""
        self.restoreState(self._default_state)

    def reset_all(self) -> None:
        """Outils → Réinitialiser edupymac: every preference and the layout back to default."""
        answer = QMessageBox.question(
            self,
            f"Réinitialiser {APP_NAME}",
            "Toutes les préférences (taille du texte, thème, auteur, fichiers récents) et la "
            "disposition des fenêtres vont revenir à leur état d'origine.\n\n"
            "Les fichiers enregistrés ne sont pas touchés. Continuer ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.settings.reset()
        self.reset_layout()

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"À propos d'{APP_NAME}",
            f"<h3>{APP_NAME} {__version__}</h3>"
            "<p>Un environnement Python simple pour le lycée, pour macOS.</p>"
            "<p>Inspiré d'<b>EduPython</b> (Vincent Maille) et de <b>PyScripter</b>. "
            "edupymac est un projet indépendant, sans lien avec ces logiciels.</p>"
            "<p>Logiciel libre sous licence GNU GPL v3 ou ultérieure.</p>",
        )

    def closeEvent(self, event: QCloseEvent | None) -> None:
        if not self.editor_tabs.close_all():  # the user cancelled an unsaved document
            if event is not None:
                event.ignore()
            return
        self.settings.save_window(self.saveGeometry(), self.saveState())
        self.editing.shutdown()
        self.running.shutdown()
        self.extras.shutdown()
        self.completion_engine.shutdown()
        super().closeEvent(event)
