"""Outils menu helpers and the Sorties panel."""

from edupymac.tools.find_in_files import FindInFilesDialog, search_files
from edupymac.tools.jupyter import JupyterDialog, JupyterServer
from edupymac.tools.output import OutputPanel
from edupymac.tools.pip import InstallModuleDialog, PipInstaller
from edupymac.tools.sqlite import (
    SQLITE_DOWNLOAD_URL,
    SqliteInstallDialog,
    find_sqlite_browser,
    install_sqlite_browser,
    launch_sqlite_browser,
    show_sqlite_browser_missing,
)

__all__ = [
    "SQLITE_DOWNLOAD_URL",
    "FindInFilesDialog",
    "InstallModuleDialog",
    "JupyterDialog",
    "JupyterServer",
    "OutputPanel",
    "PipInstaller",
    "SqliteInstallDialog",
    "find_sqlite_browser",
    "install_sqlite_browser",
    "launch_sqlite_browser",
    "search_files",
    "show_sqlite_browser_missing",
]
