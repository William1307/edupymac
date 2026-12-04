"""Main window: EduPython's layout, colours and toolbars, with the menus in the Mac menu bar.

The default layout follows EduPython 3 (see docs/reference.md):
- toolbars in one row, icons only, EduPython's buttons in EduPython's order
- the editor fills the window; its tabs sit underneath it
- left: a narrow strip holding the auto-hidden explorers (click to slide one out)
- bottom, full width: Pile d'appels, Variables, Surveillances, Points d'arrêts, Sorties,
  Messages and Console Python as tabs under one title bar
- a status bar with the Python version, engine mode, cursor position and insert mode
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPainter,
    QPalette,
)
from PyQt6.QtWidgets import (
    QApplication,
    QDockWidget,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QStackedWidget,
    QStyle,
    QStyleOptionToolButton,
    QTabBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QWidget,
)

from edupymac import APP_NAME, __version__, icons, theme
from edupymac.actions import MENUS, ActionSpec, MenuItem, SubMenuSpec
from edupymac.completion import CompletionEngine, ConsoleCompleter, EditorCompleter
from edupymac.console import ConsoleWidget
from edupymac.debugview import CallStackPanel, WatchesPanel
from edupymac.editor import EditorTabs, comment_color
from edupymac.panels import FileExplorer, OutlinePanel, VariablesPanel
from edupymac.projects import ProjectExplorer
from edupymac.settings import DEFAULT_FONT_SIZE, Settings
from edupymac.tools import OutputPanel

PYTHON_DOCS_URL = "https://docs.python.org/fr/3/"
NOT_YET = "Bientôt disponible"
# Bump when the default layout changes, so an old saved layout is ignored.
STATE_VERSION = 2

Area = Qt.DockWidgetArea


@dataclass(frozen=True)
class DockSpec:
    name: str
    title: str
    icon: str
    placeholder: str = ""
    autohide: bool = False  # starts folded into the left strip


DOCKS: tuple[DockSpec, ...] = (
    DockSpec("files", "Explorateur de fichiers", "FileExplorer", autohide=True),
    DockSpec("projects", "Explorateur de projets", "ProjectExplorer", autohide=True),
    DockSpec("outline", "Explorateur de code", "CodeExplorer", autohide=True),
    # The bottom row, in EduPython's tab order.
    DockSpec("callstack", "Pile d'appels", "CallStack"),
    DockSpec("variables", "Variables", "VariablesWin"),
    DockSpec("watches", "Surveillances", "WatchesWin"),
    DockSpec(
        "breakpoints",
        "Points d'arrêts",
        "BreakpointsWin",
        "Les points d'arrêt (F5 sur une ligne) apparaîtront ici.",
    ),
    DockSpec("output", "Sorties", "CmdOuputWin"),
    DockSpec(
        "messages",
        "Messages",
        "MessagesWin",
        "Les messages d'erreur et de recherche apparaîtront ici.",
    ),
    DockSpec("console", "Console Python", "Python"),
)
BOTTOM_DOCKS = tuple(spec.name for spec in DOCKS if not spec.autohide)

# EduPython's toolbars, left to right. None is a separator; "layout" is a dropdown menu.
TOOLBARS: tuple[tuple[str, str, tuple[str | None, ...]], ...] = (
    (
        "main",
        "Barre principale",
        (
            "new_module", "open", "save", "save_all", None, "print", None, "cut", "copy", "paste",
            None, "undo", "redo", None, "find", "find_next", "replace", "find_in_files",
            "find_results", None, "about",
        ),
    ),
    (
        "debug",
        "Barre de débogage",
        (
            "run", None, "debug", "run_to_cursor", "step_into", "step_over", "step_out",
            "pause", "stop", None, "toggle_breakpoint", "clear_breakpoints", "run_selection",
        ),
    ),
    (
        "editor",
        "Barre de l'éditeur",
        (
            "browse_back", "browse_forward", None, "dedent", "indent", None, "toggle_comment",
            None, "line_numbers", "zoom_in", "zoom_out", "word_wrap", "special_chars",
        ),
    ),
    ("view", "Barre d'affichage", ("python_versions", "styles", "layout")),
    ("tools", "Barre des outils", ("reset_layout", "jupyter", "sqlite_browser", "help_lycee")),
)  # fmt: skip
# Action id -> SVG icon in resources/icons (EduPython's own icon for each button).
ICONS: dict[str, str] = {
    "new_module": "PythonScript",
    "open": "FileOpen",
    "save": "Save",
    "save_all": "SaveAll",
    "print": "Print",
    "cut": "Cut",
    "copy": "Copy",
    "paste": "Paste",
    "undo": "Undo",
    "redo": "Redo",
    "find": "Search",
    "find_next": "FindNext",
    "replace": "Replace",
    "find_in_files": "SearchFolder",
    "find_results": "FindResults",
    "about": "Info",
    "run": "Run",
    "debug": "Debug",
    "run_to_cursor": "RunToCursor",
    "step_into": "StepIn",
    "step_over": "StepOver",
    "step_out": "StepOut",
    "pause": "Pause",
    "stop": "Abort",
    "toggle_breakpoint": "Breakpoint",
    "clear_breakpoints": "BreakpointsRemove",
    "run_selection": "Execute",
    "browse_back": "ArrowLeft",
    "browse_forward": "ArrowRight",
    "dedent": "Dedent",
    "indent": "Indent",
    "toggle_comment": "CodeComment",
    "line_numbers": "LineNumbers",
    "zoom_in": "ZoomIn",
    "zoom_out": "ZoomOut",
    "word_wrap": "WordWrap",
    "special_chars": "SpecialChars",
    "python_versions": "Python",
    "styles": "Styles",
    "layout": "Layouts",
    "reset_layout": "LayoutReset",
    "jupyter": "Jupyter",
    "sqlite_browser": "Database",
    "help_lycee": "HelpBlue",
}
# Buttons whose feature is not built yet: shown disabled, as EduPython shows them.
PENDING = frozenset({"find_in_files", "find_results", "browse_back", "browse_forward", "pause"})

ENGINE_COLOURS = {
    "inactive": "#8e8e93",
    "ready": "#46863d",  # EduPython's green light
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


class SideButton(QToolButton):
    """A button of the left strip: the panel's icon, and its title written vertically."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self.show_title = False
        self.setCheckable(True)
        self.setToolTip(title)
        self.setAccessibleName(title)

    def sizeHint(self) -> QSize:  # noqa: N802
        extra = self.fontMetrics().horizontalAdvance(self._title) + 10 if self.show_title else 0
        return QSize(26, 26 + extra)

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        panel = QStyle.PrimitiveElement.PE_PanelButtonTool
        self.style().drawPrimitive(panel, option, painter, self)
        self.icon().paint(painter, 4, 4, 18, 18)
        if self.show_title:
            painter.translate(self.width() / 2 + self.fontMetrics().ascent() / 2 - 1, 28)
            painter.rotate(90)
            painter.setPen(self.palette().color(QPalette.ColorRole.WindowText))
            painter.drawText(0, 0, self._title)
        painter.end()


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
        self.toolbars: dict[str, QToolBar] = {}
        self._side_buttons: dict[str, SideButton] = {}
        self._autohidden: set[str] = set()

        self.setWindowTitle(APP_NAME)
        self.setDockNestingEnabled(True)
        # EduPython: the tabs of the bottom panels sit under them.
        self.setTabPosition(Area.AllDockWidgetAreas, QTabWidget.TabPosition.South)
        # The bottom panels span the full window width, as in EduPython.
        self.setCorner(Qt.Corner.BottomLeftCorner, Area.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Area.BottomDockWidgetArea)
        self.resize(1200, 800)

        self._build_central()
        self._build_docks()
        self._build_menus()
        self._build_toolbars()
        self._build_side_strip()
        self._build_status_bar()
        self._add_view_toggles()
        self._connect_window_actions()

        # Imported here: the controllers import this module for type hints.
        from edupymac.debugging import DebugController
        from edupymac.editing import EditingController
        from edupymac.extras import ExtrasController
        from edupymac.projecting import ProjectController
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
        self.projects = ProjectController(self)
        self.running.client.variables_changed.connect(self.console_completer.set_namespace)
        self._mark_unimplemented_actions()

        self.settings.font_size_changed.connect(self._apply_font_size)
        self.settings.recent_files_changed.connect(self._rebuild_recent_menu)
        self.settings.theme_changed.connect(self.apply_theme)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        self._apply_font_size(self.settings.font_size())
        self._rebuild_recent_menu()

        self.apply_theme()
        self._default_state = self.saveState(STATE_VERSION)
        self._restore_layout()

    # --- construction --------------------------------------------------
    def _build_central(self) -> None:
        self.central = QStackedWidget(self)
        # With every document closed EduPython shows an empty editor area.
        welcome = QLabel()
        welcome.setObjectName("welcome")
        welcome.setAutoFillBackground(True)
        welcome.setBackgroundRole(QPalette.ColorRole.Base)
        self.welcome = welcome
        self.editor_tabs = EditorTabs(self, confirm_discard=self._confirm_discard)
        self.editor_tabs.setObjectName("editor_tabs")
        self.editor_tabs.setTabPosition(QTabWidget.TabPosition.South)  # as in EduPython
        self.central.addWidget(welcome)
        self.central.addWidget(self.editor_tabs)
        self.editor_tabs.current_editor_changed.connect(self._update_central)
        self.setCentralWidget(self.central)

    def open_startup_module(self) -> None:
        """EduPython starts on an empty ``module1``, ready to type in."""
        editor = self.editing.new_file("Python")
        editor.setModified(False)  # quitting without typing anything asks nothing

    def _build_tab_corner(self) -> None:
        """EduPython's buttons right of the editor tabs: list, previous, next, close."""
        tabs = self.editor_tabs
        corner = QToolBar(tabs)
        corner.setObjectName("editor_tab_buttons")
        corner.setIconSize(QSize(16, 16))
        self._tab_list = QMenu(corner)
        self._tab_list.aboutToShow.connect(self._fill_tab_list)
        listing = QToolButton(corner)
        listing.setMenu(self._tab_list)
        listing.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        listing.setToolTip("Liste des fichiers ouverts")
        corner.addWidget(listing)
        self._corner_icons = [(listing, "Tabs")]

        def step(delta: int) -> None:
            if tabs.count():
                tabs.setCurrentIndex((tabs.currentIndex() + delta) % tabs.count())

        for icon_name, tip, slot in (
            ("TabPrevious", "Onglet précédent", lambda: step(-1)),
            ("TabNext", "Onglet suivant", lambda: step(1)),
        ):
            action = corner.addAction(tip, slot)
            self._corner_icons.append((action, icon_name))
        corner.addAction(self.commands["close"])
        self._corner_icons.append((self.commands["close"], "TabClose"))
        tabs.setCornerWidget(corner, Qt.Corner.BottomRightCorner)

    def _fill_tab_list(self) -> None:
        self._tab_list.clear()
        tabs = self.editor_tabs
        for index in range(tabs.count()):
            self._tab_list.addAction(tabs.tabText(index), lambda i=index: tabs.setCurrentIndex(i))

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
        dock.setTitleBarWidget(self._title_bar(spec, dock))
        for signal in (dock.dockLocationChanged, dock.visibilityChanged, dock.topLevelChanged):
            signal.connect(self._schedule_tab_icons)
        self.docks[spec.name] = dock
        return dock

    def _title_bar(self, spec: DockSpec, dock: QDockWidget) -> QWidget:
        """EduPython's panel header: the title, then a pin and a close button on the right."""
        bar = QWidget(dock)
        bar.setObjectName("panel_title")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(2, 3, 4, 3)
        layout.setSpacing(2)
        layout.addWidget(QLabel(spec.title, bar), 1)
        for name, tip, slot in (
            ("pin", "Masquer automatiquement", lambda: self.toggle_autohide(spec.name)),
            ("close", "Fermer", dock.close),
        ):
            button = QToolButton(bar)
            button.setObjectName(f"panel_{name}")
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setIconSize(QSize(12, 12))
            button.clicked.connect(slot)
            layout.addWidget(button)
        return bar

    def _panel_widget(self, name: str) -> QWidget | None:
        if name == "files":
            self.file_explorer = FileExplorer()
            return self.file_explorer
        if name == "projects":
            self.project_explorer = ProjectExplorer()
            return self.project_explorer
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

        # Left: the explorers, folded into the side strip (see _build_side_strip).
        self.addDockWidget(Area.LeftDockWidgetArea, d["files"])
        self.tabifyDockWidget(d["files"], d["projects"])
        self.tabifyDockWidget(d["files"], d["outline"])

        # Bottom row, full width, every panel a tab; Console Python in front.
        first, *others = BOTTOM_DOCKS
        self.addDockWidget(Area.BottomDockWidgetArea, d[first])
        for name in others:
            self.tabifyDockWidget(d[first], d[name])
        d["console"].raise_()

        self.resizeDocks([d["files"]], [260], Qt.Orientation.Horizontal)
        self.resizeDocks([d["console"]], [220], Qt.Orientation.Vertical)

    def _build_side_strip(self) -> None:
        """The narrow left strip of auto-hidden panels; one button per panel."""
        self.side_strip = QToolBar("Panneaux masqués", self)
        self.side_strip.setObjectName("side_strip")
        self.side_strip.setMovable(False)
        self.side_strip.setOrientation(Qt.Orientation.Vertical)
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, self.side_strip)
        for spec in DOCKS:
            button = SideButton(spec.title, self.side_strip)
            button.setObjectName(f"side_{spec.name}")
            button.clicked.connect(lambda _c, n=spec.name: self.slide_out(n))
            self.docks[spec.name].visibilityChanged.connect(
                lambda visible, b=button: b.setChecked(visible)
            )
            self._side_buttons[spec.name] = button
            button.setProperty("strip_action", self.side_strip.addWidget(button))
        self._current_side = "projects"  # EduPython shows its title in the strip
        for spec in DOCKS:
            if spec.autohide:
                self._autohidden.add(spec.name)
                self.docks[spec.name].hide()
        self._sync_side_strip()

    def _sync_side_strip(self) -> None:
        for name, button in self._side_buttons.items():
            button.property("strip_action").setVisible(name in self._autohidden)
            button.show_title = name == self._current_side
            button.updateGeometry()
            button.update()
        self.side_strip.setVisible(bool(self._autohidden))

    def slide_out(self, name: str) -> None:
        """Show an auto-hidden panel (hiding the other ones), or hide it if it is shown."""
        dock = self.docks[name]
        showing = dock.isHidden()
        for other in self._autohidden:
            self.docks[other].hide()
        if showing:
            dock.show()
            dock.raise_()
        self._current_side = name
        self._sync_side_strip()

    def toggle_autohide(self, name: str) -> None:
        """The pin of a panel's title bar: fold it into the left strip, or pin it back."""
        if name in self._autohidden:
            self._autohidden.discard(name)
        else:
            self._autohidden.add(name)
            self.docks[name].hide()
            self._current_side = name
        self._sync_side_strip()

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
        action.setCheckable(spec.checkable)
        if spec.shortcuts:
            action.setShortcuts([QKeySequence(s) for s in spec.shortcuts])
        tip = spec.tip or spec.text.replace("&", "").rstrip("…")
        action.setToolTip(tip)
        action.setStatusTip(tip)
        # Disabled until something connects it; see _mark_unimplemented_actions.
        action.setEnabled(False)
        self.commands[spec.id] = action
        return action

    def _build_toolbars(self) -> None:
        for name, title, items in TOOLBARS:
            bar = QToolBar(title, self)
            bar.setObjectName(f"toolbar_{name}")
            bar.setIconSize(QSize(18, 18))
            for item in items:
                if item is None:
                    bar.addSeparator()
                elif item == "layout":
                    button = QToolButton(bar)
                    button.setObjectName("toolbar_layouts")
                    button.setMenu(self.menus["layout"])
                    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                    button.setToolTip("Mise en page")
                    self.layouts_button = button
                    bar.addWidget(button)
                else:
                    bar.addAction(self.commands[item])
            self.addToolBar(Qt.ToolBarArea.TopToolBarArea, bar)
            self.toolbars[name] = bar

        # PyScripter's find bar ("Rechercher :"), on a second row, shown by Rechercher….
        self.find_toolbar = QToolBar("Rechercher", self)
        self.find_toolbar.setObjectName("toolbar_find")
        self.find_toolbar.addWidget(QLabel("Rechercher :", self.find_toolbar))
        self.search_box = QLineEdit(self.find_toolbar)
        self.search_box.setObjectName("toolbar_search")
        self.search_box.setPlaceholderText("Rechercher")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.setFixedWidth(220)
        self.search_box.setEnabled(False)
        self.find_toolbar.addWidget(self.search_box)
        self.find_toolbar.addAction(self.commands["find_next"])
        self.find_toolbar.addAction(self.commands["find_previous"])
        self.addToolBarBreak(Qt.ToolBarArea.TopToolBarArea)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.find_toolbar)
        self.find_toolbar.hide()
        self._build_tab_corner()

    def _build_status_bar(self) -> None:
        bar = self.statusBar()
        version = f"Python {sys.version_info.major}.{sys.version_info.minor} (64bit)"
        self.status_python = QLabel(version)
        self.status_python.setToolTip("Version de Python utilisée pour exécuter les programmes")
        self.status_engine_mode = QLabel("Distant")  # programs run in their own process
        self.status_engine_mode.setToolTip("Les programmes s'exécutent dans un moteur distant")
        self.status_position = QLabel("1:1")
        self.status_modified = QLabel("")
        self.status_mode = QLabel("Insérer")
        self.status_engine = QLabel("●")
        for label, width in (
            (self.status_python, 160),
            (self.status_engine_mode, 130),
            (self.status_position, 110),
            (self.status_modified, 110),
            (self.status_mode, 120),
        ):
            label.setMinimumWidth(width)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bar.addPermanentWidget(label)
        bar.addPermanentWidget(self.status_engine)
        self.set_engine_state("inactive")
        bar.showMessage("Prêt")

    def _add_view_toggles(self) -> None:
        view = self.menus["view"]
        first = view.actions()[0]
        for spec in DOCKS:
            toggle = self.docks[spec.name].toggleViewAction()
            toggle.setObjectName(f"action_show_{spec.name}")
            view.insertAction(first, toggle)
        for name, bar in self.toolbars.items():
            toggle = bar.toggleViewAction()
            toggle.setObjectName(f"action_show_toolbar_{name}")
            view.insertAction(first, toggle)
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
            "python_versions": self.show_python_version,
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
        self.status_engine.setStyleSheet(
            f"color: {ENGINE_COLOURS[state]}; font-size: 14px; border: none; padding: 0 6px;"
        )
        self.status_engine.setToolTip(f"Interpréteur Python : {labels[state]}")
        self.status_engine.setProperty("state", state)

    # --- theme ---------------------------------------------------------
    def apply_theme(self, *_args) -> None:
        """EduPython's dark or light style, as chosen in Options (or following macOS)."""
        name = theme.resolve(self.settings.theme())
        palette = theme.palette(name)
        QApplication.setPalette(palette)
        self.setStyleSheet(theme.stylesheet(name))
        # Only the Python version greeting is coloured, in the « # Créé par » colour.
        self.console.set_banner_color(QColor(comment_color(name)))
        for action_id, icon_name in ICONS.items():
            if action_id in self.commands:
                self.commands[action_id].setIcon(icons.icon(icon_name, palette))
        self.layouts_button.setIcon(icons.icon("Layouts", palette))
        for widget, icon_name in self._corner_icons:
            widget.setIcon(icons.icon(icon_name, palette))
        for spec in DOCKS:
            dock = self.docks[spec.name]
            dock.setWindowIcon(icons.icon(spec.icon, palette))
            self._side_buttons[spec.name].setIcon(icons.icon(spec.icon, palette))
            title = dock.titleBarWidget()
            title.findChild(QToolButton, "panel_pin").setIcon(icons.icon("Pin", palette))
            title.findChild(QToolButton, "panel_close").setIcon(icons.icon("Close", palette))
        self.editing._apply_theme(self.settings.theme())
        self._refresh_tab_icons()

    def _schedule_tab_icons(self, *_args) -> None:
        QTimer.singleShot(0, self._refresh_tab_icons)  # after Qt has rebuilt its tab bars

    def _refresh_tab_icons(self) -> None:
        """EduPython's panel tabs have icons; Qt's dock tab bars show only the title."""
        icon_by_title = {dock.windowTitle(): dock.windowIcon() for dock in self.docks.values()}
        for bar in self.findChildren(QTabBar):
            if bar.parent() is self:  # the dock tab bars, not the editor's
                for index in range(bar.count()):
                    bar.setTabIcon(index, icon_by_title.get(bar.tabText(index), QIcon()))

    def show_python_version(self) -> None:
        """Exécuter → Versions du Python: edupymac ships one Python, shown here."""
        QMessageBox.information(
            self,
            "Versions du Python",
            f"Les programmes s'exécutent avec {self.status_python.text()}, "
            f"installé avec {APP_NAME}.",
        )

    def open_path(self, path: str) -> None:
        """Open a file in the editor (used by recent files; see EditingController)."""
        self.editing.open_path(path)

    def _apply_font_size(self, size: int) -> None:
        """The editors and the console follow the zoom; panels keep a readable size."""
        for editor in self.editor_tabs.editors():
            editor.set_font_size(size)
        self.console.set_font_size(size)
        font = monospace_font(size)
        for name in ("messages", "output", "callstack", "watches", "breakpoints"):
            widget = self.docks[name].widget()
            if widget is not None:
                widget.setFont(font)

    def _restore_layout(self) -> None:
        geometry = self.settings.window_geometry()
        if geometry is not None:
            self.restoreGeometry(geometry)
        state = self.settings.window_state()
        if state is not None:
            self.restoreState(state, STATE_VERSION)

    def reset_layout(self) -> None:
        """Affichage → Mise en page → Par défaut."""
        self.restoreState(self._default_state, STATE_VERSION)
        self._autohidden = {spec.name for spec in DOCKS if spec.autohide}
        self._current_side = "projects"  # EduPython shows its title in the strip
        for name in self._autohidden:
            self.docks[name].hide()
        self._sync_side_strip()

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
            "<p><b>Pourquoi edupymac ?</b> J'adore EduPython : il est simple et facile à "
            "prendre en main, et pourtant il a tout ce qu'il faut pour apprendre Python. "
            "Mais il ne fonctionne que sous Windows. edupymac l'apporte aux Mac à puce "
            "Apple, en natif, avec la même fenêtre et les mêmes outils.</p>"
            "<p>Inspiré d'<b>EduPython</b> (Vincent Maille) et de <b>PyScripter</b>. "
            "edupymac est un projet indépendant, sans lien avec ces logiciels.</p>"
            "<p>Icônes : jeu « Material » de PyScripter (licence MIT).</p>"
            "<p>Logiciel libre sous licence GNU GPL v3 ou ultérieure.</p>",
        )

    def closeEvent(self, event: QCloseEvent | None) -> None:
        # Cancelled while asked to save the project or a document: stay open.
        if not self.projects.confirm_close() or not self.editor_tabs.close_all():
            if event is not None:
                event.ignore()
            return
        self.settings.save_window(self.saveGeometry(), self.saveState(STATE_VERSION))
        self.editing.shutdown()
        self.running.shutdown()
        self.extras.shutdown()
        self.completion_engine.shutdown()
        super().closeEvent(event)
