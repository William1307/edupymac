"""New-file templates, as offered by EduPython's "Nouveau fichier…" (Lycée / Python / Tortue)."""

import getpass
import sys
from datetime import date

TEMPLATE_NAMES: tuple[str, ...] = ("Lycée", "Python", "Tortue")

_BODIES: dict[str, str] = {
    "Lycée": "from lycee import *\n\n",
    "Python": "\n\n",
    "Tortue": "from turtle import *\n\n\n\ndone()  # garde la fenêtre de la tortue ouverte\n",
}


def header(user: str | None = None, today: date | None = None) -> str:
    """EduPython's first line: ``# Créé par <user>, le <jj/mm/aaaa> en Python 3.x``."""
    user = user or _user_name()
    today = today or date.today()
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    return f"# Créé par {user}, le {today:%d/%m/%Y} en Python {version}\n"


def render(name: str, user: str | None = None, today: date | None = None) -> str:
    """The full text of a new file from template ``name``."""
    if name not in _BODIES:
        raise ValueError(f"Unknown template: {name!r}")
    return header(user, today) + _BODIES[name]


def cursor_line(name: str) -> int:
    """1-based line where the cursor should start in a new file from ``name``."""
    return {"Lycée": 3, "Python": 3, "Tortue": 4}[name]  # EduPython's module1 starts at 3:1


def _user_name() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - no login name available
        return "élève"
