"""Edge cases for the preferences model and the Options dialog."""

import pytest

from edupymac.preferences import Preferences, PreferencesDialog
from edupymac.preferences.model import MAX_FONT_SIZE, MIN_FONT_SIZE

# --- Preferences -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (MIN_FONT_SIZE, MIN_FONT_SIZE),
        (MIN_FONT_SIZE - 1, MIN_FONT_SIZE),
        (MAX_FONT_SIZE, MAX_FONT_SIZE),
        (MAX_FONT_SIZE + 1, MAX_FONT_SIZE),
        (-5, MIN_FONT_SIZE),
        (10**9, MAX_FONT_SIZE),
        ("20", 20),
        (12.9, 12),
    ],
)
def test_font_size_boundaries_and_types(value, expected):
    assert Preferences(font_size=value).font_size == expected


def test_font_size_clamped_on_later_assignment_too():
    prefs = Preferences()
    prefs.font_size = 1000
    assert prefs.font_size == MAX_FONT_SIZE


@pytest.mark.parametrize("theme", ["", "Sombre", "dark", " clair"])
def test_unknown_or_badly_written_themes_are_refused(theme):
    with pytest.raises(ValueError):
        Preferences(theme=theme)


def test_empty_font_size_text_is_refused():
    with pytest.raises(ValueError):
        Preferences(font_size="")


def test_author_is_kept_as_given():
    assert Preferences(author="").author == ""
    long_name = "Élève " * 2000
    assert Preferences(author=long_name).author == long_name


# --- PreferencesDialog -------------------------------------------------------------------


@pytest.fixture
def make_dialog(qtbot):
    def make(prefs):
        dlg = PreferencesDialog(prefs)
        qtbot.addWidget(dlg)
        return dlg

    return make


def test_dialog_strips_an_author_made_only_of_spaces(make_dialog):
    dlg = make_dialog(Preferences())
    dlg._author.setText("    ")
    assert dlg.preferences().author == ""


def test_dialog_keeps_a_very_long_author_name(make_dialog):
    name = "Zoé " * 500
    dlg = make_dialog(Preferences(author=name))
    assert dlg.preferences().author == name.strip()


@pytest.mark.parametrize("size", [MIN_FONT_SIZE, MAX_FONT_SIZE])
def test_dialog_round_trips_the_font_size_bounds(make_dialog, size):
    assert make_dialog(Preferences(font_size=size)).preferences().font_size == size


def test_dialog_spin_box_refuses_values_outside_the_bounds(make_dialog):
    dlg = make_dialog(Preferences())
    dlg._font_size.setValue(MAX_FONT_SIZE + 50)
    assert dlg.preferences().font_size == MAX_FONT_SIZE
    dlg._font_size.setValue(0)
    assert dlg.preferences().font_size == MIN_FONT_SIZE


@pytest.mark.parametrize("theme", ["sombre", "clair"])
def test_dialog_round_trips_each_theme(make_dialog, theme):
    assert make_dialog(Preferences(theme=theme)).preferences().theme == theme


def test_dialog_returns_a_new_object_each_time(make_dialog):
    prefs = Preferences(font_size=20)
    dlg = make_dialog(prefs)
    first, second = dlg.preferences(), dlg.preferences()
    assert first == second == prefs
    assert first is not second and first is not prefs
