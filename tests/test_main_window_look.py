"""EduPython's look: its toolbars and icons, colours, panel tabs and the left strip."""

from PyQt6.Qsci import QsciScintilla
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QIcon, QPalette, QTextFormat
from PyQt6.QtWidgets import QApplication, QTabBar, QTabWidget

from edupymac import icons, theme
from edupymac.main_window import DOCKS, ICONS, PENDING, TOOLBARS


def _opaque_colours(icon: QIcon, mode: QIcon.Mode = QIcon.Mode.Normal) -> set[str]:
    image = icon.pixmap(QSize(32, 32), mode).toImage()
    return {
        image.pixelColor(x, y).name()
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha() == 255
    }


def test_toolbars_have_edupythons_buttons_in_order(window):
    for name, _title, items in TOOLBARS:
        bar = window.toolbars[name]
        expected = [window.commands[i] for i in items if i not in (None, "layout")]
        assert [a for a in bar.actions() if a in window.commands.values()] == expected, name


def test_every_toolbar_button_has_an_icon_and_a_french_tooltip(window):
    assert set(ICONS) - {"layout"} <= set(window.commands)
    for action_id in ICONS.keys() - {"layout"}:
        action = window.commands[action_id]
        assert not action.icon().isNull(), action_id
        assert action.toolTip(), action_id
    assert window.commands["copy"].toolTip() == "Copier"
    assert window.commands["cut"].toolTip() == "Couper"


def test_icons_take_the_text_colour_but_keep_their_own_colours():
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#ff00ff"))
    assert "#ff00ff" in _opaque_colours(icons.icon("Cut", palette))
    assert "#ff00ff" not in _opaque_colours(icons.icon("Run", palette))  # stays green


def test_disabled_icons_are_faded(window):
    stop = window.commands["stop"].icon()
    assert _opaque_colours(stop) and not _opaque_colours(stop, QIcon.Mode.Disabled)


def test_theme_choice_sets_edupythons_colours(window, settings):
    settings.set_theme("clair")
    assert QApplication.palette().color(QPalette.ColorRole.Window).name() == "#f0f0f0"
    settings.set_theme("sombre")
    assert QApplication.palette().color(QPalette.ColorRole.Window).name() == "#3a474e"
    assert QApplication.palette().color(QPalette.ColorRole.Base).name() == "#1f1f26"


def test_only_the_console_banner_has_the_colour_of_the_cree_par_comment(window, settings, qtbot):
    console = window.console

    def colour_of(text: str) -> str:
        found = console.document().find(text)
        return found.charFormat().foreground().color().name()

    settings.set_theme("sombre")
    assert console.palette().color(QPalette.ColorRole.Text) == QApplication.palette().color(
        QPalette.ColorRole.Text
    )
    console.append_output("Python 3.13 (banner)\n", "banner")
    assert colour_of("banner") == "#c38e30"
    console.show_prompt()
    qtbot.keyClicks(console, "typed")
    assert (
        not console.document()
        .find("typed")
        .charFormat()
        .hasProperty(QTextFormat.Property.ForegroundBrush)
    )  # so typed text takes the palette's text colour (white in sombre)
    settings.set_theme("clair")
    console.append_output("again (banner2)\n", "banner")
    assert colour_of("banner2") == "#008000"


def test_automatique_follows_macos(monkeypatch):
    class Hints:
        def __init__(self, scheme):
            self._scheme = scheme

        def colorScheme(self):  # noqa: N802
            return self._scheme

    from PyQt6.QtCore import Qt

    monkeypatch.setattr(theme.QGuiApplication, "styleHints", lambda: Hints(Qt.ColorScheme.Dark))
    assert theme.resolve("automatique") == "sombre"
    monkeypatch.setattr(theme.QGuiApplication, "styleHints", lambda: Hints(Qt.ColorScheme.Light))
    assert theme.resolve("automatique") == "clair"
    assert theme.resolve("sombre") == "sombre"


def test_explorers_start_folded_in_the_left_strip(window):
    window.show()
    for name in ("files", "projects", "outline"):
        assert window.docks[name].isHidden(), name
    assert window.side_strip.isVisible()
    window.slide_out("files")
    assert window.docks["files"].isVisible()
    window.slide_out("outline")  # one panel out at a time
    assert window.docks["outline"].isVisible() and window.docks["files"].isHidden()
    window.slide_out("outline")
    assert window.docks["outline"].isHidden()


def test_the_pin_folds_a_panel_and_pins_it_back(window):
    window.show()
    console = window.docks["console"]
    window.toggle_autohide("console")
    assert console.isHidden()
    window.slide_out("console")
    window.toggle_autohide("console")  # pinned back: stays open
    assert console.isVisible()
    window.toggle_autohide("files")
    window.toggle_autohide("projects")
    window.toggle_autohide("outline")
    assert not window.side_strip.isVisible()  # nothing left to fold


def test_bottom_panels_are_tabs_with_icons(window, qtbot):
    window.show()
    bottom = [spec.title for spec in DOCKS if not spec.autohide]

    def tab_icons() -> dict[str, bool]:
        found = {}
        for bar in window.findChildren(QTabBar):
            if bar.parent() is window:
                for i in range(bar.count()):
                    found[bar.tabText(i)] = not bar.tabIcon(i).isNull()
        return found

    qtbot.waitUntil(lambda: all(tab_icons().get(title) for title in bottom))


def test_editor_tabs_sit_under_the_editor(window):
    assert window.editor_tabs.tabPosition() == QTabWidget.TabPosition.South


def test_view_toggles_reach_the_editors(window):
    editor = window.editing.new_file("Python")
    assert editor.marginWidth(0) > 0
    window.commands["line_numbers"].trigger()
    assert editor.marginWidth(0) == 0
    window.commands["word_wrap"].trigger()
    assert editor.wrapMode() == QsciScintilla.WrapMode.WrapWord
    window.commands["special_chars"].trigger()
    assert editor.eolVisibility()
    editor.set_font_size(20)  # zooming keeps the line numbers hidden
    assert editor.marginWidth(0) == 0
    second = window.editing.new_file("Python")  # new documents get the same options
    assert second.marginWidth(0) == 0 and second.wrapMode() == QsciScintilla.WrapMode.WrapWord


def test_rechercher_opens_the_find_bar(window):
    window.show()
    assert window.find_toolbar.isHidden()
    window.commands["find"].trigger()
    assert window.find_toolbar.isVisible()


def test_pending_buttons_are_shown_disabled(window):
    for action_id in PENDING:
        assert not window.commands[action_id].isEnabled(), action_id
