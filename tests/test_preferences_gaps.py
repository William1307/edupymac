"""Preferences behaviour that mutation testing found unpinned (see the round-2 PR)."""

import pytest
from PyQt6.QtWidgets import QDialogButtonBox, QSpinBox

from edupymac.preferences import Preferences, PreferencesDialog
from edupymac.preferences.model import MAX_FONT_SIZE, MIN_FONT_SIZE


@pytest.fixture
def dialog(qtbot):
    d = PreferencesDialog(Preferences(font_size=12, theme="sombre", author=""))
    qtbot.addWidget(d)
    return d


def test_font_size_spin_box_has_the_model_bounds(dialog):
    spin = dialog.findChild(QSpinBox)
    assert (spin.minimum(), spin.maximum()) == (MIN_FONT_SIZE, MAX_FONT_SIZE)


@pytest.mark.parametrize(
    ("role", "signal"),
    [
        (QDialogButtonBox.ButtonRole.AcceptRole, "accepted"),
        (QDialogButtonBox.ButtonRole.RejectRole, "rejected"),
    ],
)
def test_ok_and_cancel_close_the_dialog(qtbot, dialog, role, signal):
    box = dialog.findChild(QDialogButtonBox)
    button = next(b for b in box.buttons() if box.buttonRole(b) == role)
    with qtbot.waitSignal(getattr(dialog, signal), timeout=1000):
        button.click()


def test_unknown_theme_errors_name_the_value(settings):
    with pytest.raises(ValueError, match=r"^unknown theme: 'rose'$"):
        Preferences(font_size=12, theme="rose", author="")
    with pytest.raises(ValueError, match=r"^Unknown theme: 'rose'$"):
        settings.set_theme("rose")
