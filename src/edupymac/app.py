"""Application entry point."""

import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from edupymac import APP_NAME, ORG_NAME, __version__
from edupymac.main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    app = QApplication(sys.argv if argv is None else argv)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "resources" / "edupymac.svg")))
    # Fusion paints every widget with EduPython's palette (the macOS style ignores it).
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    window.open_startup_module()
    window.running.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
