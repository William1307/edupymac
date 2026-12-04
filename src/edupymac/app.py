"""Application entry point."""

import sys

from PyQt6.QtWidgets import QApplication

from edupymac import APP_NAME, ORG_NAME, __version__
from edupymac.main_window import AppStyle, MainWindow


def main(argv: list[str] | None = None) -> int:
    app = QApplication(sys.argv if argv is None else argv)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle(AppStyle())

    window = MainWindow()
    window.show()
    window.running.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
