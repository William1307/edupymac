import pytest

from edupymac.preferences import Preferences


def test_defaults():
    p = Preferences()
    assert (p.font_size, p.theme, p.author) == (13, "automatique", "")


def test_font_size_clamped():
    assert Preferences(font_size=2).font_size == 8
    assert Preferences(font_size=500).font_size == 40
    p = Preferences()
    p.font_size = 99
    assert p.font_size == 40


def test_theme_validated():
    assert Preferences(theme="clair").theme == "clair"
    with pytest.raises(ValueError):
        Preferences(theme="rose")
    p = Preferences()
    with pytest.raises(ValueError):
        p.theme = "rose"
    assert p.theme == "automatique"
