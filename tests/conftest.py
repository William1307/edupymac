import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PyQt6.QtCore import QSettings  # noqa: E402

from edupymac.settings import Settings  # noqa: E402


@pytest.fixture
def settings(tmp_path):
    """Settings stored in a throwaway ini file, never the user's real preferences."""
    return Settings(QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat))


@pytest.fixture
def window(qtbot, settings):
    from edupymac.main_window import MainWindow

    win = MainWindow(settings)
    qtbot.addWidget(win)
    return win
