"""The window's look: one icon set, flat panel headers, tabs on the left."""

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPalette
from PyQt6.QtWidgets import QApplication, QLabel, QStyle, QToolButton

from edupymac import icons
from edupymac.main_window import TOOLBAR_ACTIONS, AppStyle


def _centre_colour(icon: QIcon, mode: QIcon.Mode = QIcon.Mode.Normal) -> QColor:
    image = icon.pixmap(QSize(64, 64), mode).toImage()
    # The run triangle, the stop square and the "new" page's plus all cross the centre.
    return image.pixelColor(image.width() // 2, image.height() // 2)


def test_every_toolbar_button_has_an_icon(window):
    for action_id in filter(None, TOOLBAR_ACTIONS):
        assert not window.commands[action_id].icon().isNull(), action_id


def test_run_is_green_and_stop_is_red_but_grey_when_disabled(window):
    assert _centre_colour(window.commands["run"].icon()).name() == icons.GREEN
    stop = window.commands["stop"].icon()
    assert _centre_colour(stop).name() == icons.RED
    assert _centre_colour(stop, QIcon.Mode.Disabled).name() != icons.RED


def test_icons_follow_a_light_dark_switch(window, qtbot):
    # A system appearance change arrives as a new application palette (posted events).
    original = QApplication.palette()
    palette = QPalette(original)
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#ff00ff"))
    explorer_up = window.file_explorer.findChildren(QToolButton)[0]
    try:
        QApplication.setPalette(palette)
        qtbot.waitUntil(lambda: _centre_colour(window.commands["new"].icon()).name() == "#ff00ff")
        qtbot.waitUntil(lambda: _centre_colour(explorer_up.icon()).name() == "#ff00ff")
    finally:
        QApplication.setPalette(original)


def test_tabbed_panels_show_tabs_only_and_a_lone_panel_shows_its_title(window, qtbot):
    window.show()
    console, files = window.docks["console"], window.docks["files"]
    qtbot.waitUntil(lambda: not isinstance(console.titleBarWidget(), QLabel))
    assert console.titleBarWidget() is not None  # an empty bar: Qt's own would come back
    title = files.titleBarWidget()
    assert isinstance(title, QLabel)
    assert title.text() == "Explorateur de fichiers"


def test_a_floating_panel_gets_a_normal_window_frame(window, qtbot):
    window.show()
    dock = window.docks["files"]
    dock.setFloating(True)
    qtbot.waitUntil(lambda: dock.titleBarWidget() is None)
    dock.setFloating(False)
    qtbot.waitUntil(lambda: isinstance(dock.titleBarWidget(), QLabel))


def test_a_panel_left_alone_in_its_tab_group_gets_its_title_back(window, qtbot):
    window.show()
    outline = window.docks["outline"]
    qtbot.waitUntil(lambda: not isinstance(outline.titleBarWidget(), QLabel))
    window.docks["messages"].close()
    qtbot.waitUntil(lambda: isinstance(outline.titleBarWidget(), QLabel))


def test_tabs_are_aligned_left():
    hint = AppStyle().styleHint(QStyle.StyleHint.SH_TabBar_Alignment)
    assert hint == Qt.AlignmentFlag.AlignLeft.value


def test_file_explorer_buttons_are_flat_icons_with_tooltips(window):
    buttons = window.file_explorer.findChildren(QToolButton)
    assert [b.toolTip() for b in buttons] == [
        "Dossier parent",
        "Dossier personnel",
        "Choisir un dossier",
    ]
    assert all(b.autoRaise() and not b.icon().isNull() and not b.text() for b in buttons)
