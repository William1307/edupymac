"""Aide lycee behaviour that mutation testing found unpinned (see the round-2 hardening PR)."""

import pytest
from PyQt6.QtWidgets import QLineEdit, QTextBrowser

from edupymac.learning import LYCEE_FUNCTIONS, LYCEE_VERSION, LyceeHelpDialog


@pytest.fixture
def dialog(qtbot):
    d = LyceeHelpDialog()
    qtbot.addWidget(d)
    return d


def details(dialog):
    return dialog.findChild(QTextBrowser).toPlainText()


def test_search_field(dialog):
    search = dialog.findChild(QLineEdit)
    assert search.placeholderText() == "Rechercher une fonction…"
    assert search.isClearButtonEnabled()


def test_opens_on_the_module_version(dialog):
    assert details(dialog) == f"Module lycee version {LYCEE_VERSION}."


@pytest.mark.parametrize(
    "function", [LYCEE_FUNCTIONS[0], LYCEE_FUNCTIONS[-1]], ids=lambda f: f.name
)
def test_function_details_read_signature_description_example(dialog, function):
    dialog.select(function.name)
    expected = [function.signature, function.description, "Exemple", function.example]
    assert details(dialog) == "\n".join(expected)
