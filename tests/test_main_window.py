from collections import Counter

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QAction, QKeySequence

from edupymac.actions import MENUS, iter_actions
from edupymac.main_window import DOCKS, MainWindow
from edupymac.settings import DEFAULT_FONT_SIZE, Settings


def shortcut_strings(action: QAction) -> list[str]:
    return [s.toString() for s in action.shortcuts()]


def test_menu_bar_matches_edupython(window):
    titles = [a.text() for a in window.menuBar().actions()]
    assert titles == [m.title for m in MENUS]
    assert [t.replace("&", "") for t in titles] == [
        "Fichier",
        "Edition",
        "Rechercher",
        "Affichage",
        "Exécuter",
        "Outils",
        "Aide",
    ]


def test_every_spec_has_an_action(window):
    ids = [spec.id for spec in iter_actions()]
    assert len(ids) == len(set(ids)), "duplicate action ids"
    assert set(window.commands) == set(ids)


def test_no_two_actions_share_a_shortcut(window):
    shortcuts = Counter(s for a in window.commands.values() for s in shortcut_strings(a) if s)
    assert [s for s, n in shortcuts.items() if n > 1] == []


def test_edupython_shortcuts_come_first(window):
    # EduPython's Windows Ctrl shortcuts; on macOS Qt shows Ctrl as Cmd.
    c = window.commands
    assert shortcut_strings(c["run"]) == ["Ctrl+F9", "Ctrl+R"]
    assert shortcut_strings(c["run_selection"])[0] == "Ctrl+F7"
    assert shortcut_strings(c["stop"]) == ["Ctrl+F2", "Ctrl+."]
    assert shortcut_strings(c["sqlite_browser"]) == ["Ctrl+B"]
    assert QKeySequence(QKeySequence.StandardKey.New).toString() in shortcut_strings(c["new"])


def test_mac_app_menu_roles(window):
    assert window.commands["quit"].menuRole() == QAction.MenuRole.QuitRole
    assert window.commands["preferences"].menuRole() == QAction.MenuRole.PreferencesRole
    assert window.commands["about"].menuRole() == QAction.MenuRole.AboutRole


def test_reset_layout_lives_in_mise_en_page(window):
    assert window.commands["reset_layout"] in window.menus["layout"].actions()
    assert window.menus["layout"].menuAction() in window.menus["view"].actions()


def test_all_docks_exist_and_toggle_from_view_menu(window):
    assert set(window.docks) == {spec.name for spec in DOCKS}
    view_actions = window.menus["view"].actions()
    for name, dock in window.docks.items():
        assert dock.toggleViewAction() in view_actions, name


def test_default_layout_matches_edupython(window):
    window.show()
    d = window.docks
    area = window.dockWidgetArea
    assert area(d["files"]) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert area(d["outline"]) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert set(window.tabifiedDockWidgets(d["outline"])) == {d["messages"]}
    # Console Python, Variables and Sorties share the bottom row as tabs.
    for name in ("console", "variables", "output"):
        assert area(d[name]) == Qt.DockWidgetArea.BottomDockWidgetArea, name
    assert {d["variables"], d["output"]} <= set(window.tabifiedDockWidgets(d["console"]))
    assert window.corner(Qt.Corner.BottomLeftCorner) == Qt.DockWidgetArea.BottomDockWidgetArea
    # Surveillances floats and starts hidden; so does the call stack.
    assert d["watches"].isFloating()
    assert d["watches"].isHidden()
    assert d["callstack"].isHidden()
    assert not d["console"].isHidden()


def test_status_bar(window):
    assert window.status_position.text() == "1: 1"
    assert window.status_mode.text() == "Insérer"
    assert window.status_engine.property("state") == "inactive"
    window.set_engine_state("busy")
    assert window.status_engine.property("state") == "busy"


def test_toolbar_has_search_box(window):
    assert window.search_box.placeholderText() == "Rechercher"


# Usable with no document open and before the interpreter has started.
ALWAYS_ENABLED = {
    "new",
    "open",
    "undo",
    "redo",
    "cut",
    "copy",
    "paste",
    "select_all",
    "find",
    "quit",
    "zoom_in",
    "zoom_out",
    "zoom_reset",
    "reset_layout",
    "help_python",
    "help_lycee",
    "about",
    "sqlite_browser",
    "jupyter",
    "install_module",
    "preferences",
    "styles",
    "reset_all",
}


def test_enabled_actions_without_a_document(window):
    enabled = {k for k, a in window.commands.items() if a.isEnabled()}
    assert enabled == ALWAYS_ENABLED


def test_every_action_is_implemented(window):
    missing = [k for k, a in window.commands.items() if not a.property("implemented")]
    assert missing == []


def test_zoom_changes_and_persists_font_size(window, settings):
    console = window.docks["console"].widget()
    window.commands["zoom_in"].trigger()
    assert settings.font_size() == DEFAULT_FONT_SIZE + 1
    assert console.font().pointSize() == DEFAULT_FONT_SIZE + 1
    window.commands["zoom_reset"].trigger()
    assert console.font().pointSize() == DEFAULT_FONT_SIZE


def test_layout_is_saved_and_restored(qtbot, tmp_path):
    path = str(tmp_path / "layout.ini")
    first = MainWindow(Settings(QSettings(path, QSettings.Format.IniFormat)))
    qtbot.addWidget(first)
    first.show()
    first.docks["files"].hide()
    first.docks["watches"].show()
    first.close()

    second = MainWindow(Settings(QSettings(path, QSettings.Format.IniFormat)))
    qtbot.addWidget(second)
    second.show()
    assert second.docks["files"].isHidden()
    assert not second.docks["watches"].isHidden()

    second.commands["reset_layout"].trigger()
    assert not second.docks["files"].isHidden()
    assert second.docks["watches"].isHidden()
    assert second.docks["watches"].isFloating()


def test_recent_files_menu(window, settings):
    assert [a.text() for a in window.menus["recent"].actions()] == ["(aucun fichier récent)"]
    settings.add_recent_file("/tmp/a.py")
    settings.add_recent_file("/tmp/b.py")
    settings.add_recent_file("/tmp/a.py")
    texts = [a.text() for a in window.menus["recent"].actions() if not a.isSeparator()]
    assert texts == ["/tmp/a.py", "/tmp/b.py", "Effacer la liste"]


def test_reset_all_restores_preferences_and_layout_after_confirming(window, settings, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    asked = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: asked.append(a) or QMessageBox.StandardButton.Yes
    )
    settings.set_font_size(DEFAULT_FONT_SIZE + 5)
    settings.set_theme("clair")
    window.docks["watches"].setFloating(False)
    window.commands["reset_all"].trigger()
    assert asked[0][-1] == QMessageBox.StandardButton.No  # No is the default button
    assert settings.font_size() == DEFAULT_FONT_SIZE
    assert window.docks["console"].widget().font().pointSize() == DEFAULT_FONT_SIZE
    assert settings.theme() == "sombre"
    assert window.saveState() == window._default_state


def test_reset_all_does_nothing_when_refused(window, settings, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    settings.set_theme("clair")
    window.commands["reset_all"].trigger()
    assert settings.theme() == "clair"
