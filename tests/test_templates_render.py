import sys
from datetime import date

import pytest

from edupymac import templates


def test_header_matches_edupython_format():
    text = templates.header("alice", date(2026, 9, 1))
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert text == f"# Créé par alice, le 01/09/2026 en Python {version}\n"


@pytest.mark.parametrize("name", templates.TEMPLATE_NAMES)
def test_every_template_starts_with_the_header_and_compiles(name):
    text = templates.render(name, "bob", date(2026, 1, 2))
    assert text.startswith("# Créé par bob, le 02/01/2026")
    compile(text, name, "exec")
    assert 1 <= templates.cursor_line(name) <= text.count("\n") + 1


def test_lycee_template_imports_lycee():
    assert "from lycee import *" in templates.render("Lycée", "x")


def test_unknown_template_is_rejected():
    with pytest.raises(ValueError):
        templates.render("Fortran")
