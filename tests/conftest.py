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

    # Closing the window at teardown must never block on a "save changes?" dialog.
    win = MainWindow(settings, confirm_discard=lambda _title: "discard")
    qtbot.addWidget(win)
    return win


@pytest.fixture
def live_window(window, qtbot):
    """A window whose Python process is running and showing its prompt."""
    with qtbot.waitSignal(window.running.client.state_changed, timeout=15000):
        window.running.start()
    qtbot.waitUntil(lambda: window.running.client.state == "ready", timeout=15000)
    yield window
    window.running.shutdown()
