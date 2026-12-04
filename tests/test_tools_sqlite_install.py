"""Installing DB Browser for SQLite: download, checksum, copy, and the progress dialog.

Never touches the network or hdiutil: urlopen and subprocess.run are replaced.
"""

import hashlib
import io
import subprocess
import sys
import threading
import urllib.error
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMessageBox, QPushButton

from edupymac.tools import sqlite
from edupymac.tools.sqlite import (
    APP_NAME,
    InstallError,
    SqliteInstallDialog,
    find_sqlite_browser,
    install_sqlite_browser,
)

PAYLOAD = b"fake dmg " * 20000  # several 64 KiB chunks
PAYLOAD_SHA = hashlib.sha256(PAYLOAD).hexdigest()


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length: bool = True):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))} if length else {}


@pytest.fixture
def net(monkeypatch):
    """urlopen serves PAYLOAD; returns the list of requested URLs."""
    urls = []

    def fake_urlopen(url, timeout=None):
        urls.append(url)
        return FakeResponse(PAYLOAD)

    monkeypatch.setattr(sqlite.urllib.request, "urlopen", fake_urlopen)
    return urls


@pytest.fixture
def tools(monkeypatch):
    """subprocess.run records commands; ditto creates the destination app."""
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[0] == "hdiutil" and cmd[1] == "attach":
            assert Path(cmd[-1]).read_bytes() == PAYLOAD  # the dmg exists while mounted
        if cmd[0] == "ditto":
            (Path(cmd[2]) / "Contents").mkdir(parents=True)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(sqlite.subprocess, "run", fake_run)
    return calls


def install(dest, **kwargs):
    return install_sqlite_browser(dest, sha256=PAYLOAD_SHA, **kwargs)


# --- installer ---------------------------------------------------------------------------


def test_pinned_release_is_the_universal_dmg():
    assert sqlite.DMG_URL.startswith(
        "https://github.com/sqlitebrowser/sqlitebrowser/releases/download/"
    )
    assert sqlite.DMG_URL.endswith(".dmg")
    assert len(sqlite.DMG_SHA256) == 64


def test_install_downloads_verifies_mounts_and_copies(net, tools, tmp_path):
    progress = []
    app = install(tmp_path / "dest", progress=lambda done, total: progress.append((done, total)))
    assert app == tmp_path / "dest" / APP_NAME
    assert (app / "Contents").is_dir()
    assert net == [sqlite.DMG_URL]
    assert progress[-1] == (len(PAYLOAD), len(PAYLOAD))
    assert len(progress) > 1
    attach, ditto, detach = tools
    assert attach[:2] == ["hdiutil", "attach"]
    assert {"-nobrowse", "-readonly"} <= set(attach)
    mount = attach[attach.index("-mountpoint") + 1]
    assert ditto == ["ditto", f"{mount}/{APP_NAME}", ditto[2]]
    assert detach[:2] == ["hdiutil", "detach"] and mount in detach
    assert not Path(attach[-1]).exists()  # the dmg is deleted
    assert sorted(p.name for p in (tmp_path / "dest").iterdir()) == [APP_NAME]


def test_install_without_content_length_reports_unknown_total(monkeypatch, tools, tmp_path):
    monkeypatch.setattr(
        sqlite.urllib.request, "urlopen", lambda url, timeout=None: FakeResponse(PAYLOAD, False)
    )
    progress = []
    install(tmp_path, progress=lambda done, total: progress.append((done, total)))
    assert progress[-1] == (len(PAYLOAD), 0)


def test_checksum_mismatch_refuses_to_install(net, tools, tmp_path):
    with pytest.raises(InstallError, match="pas celui attendu"):
        install_sqlite_browser(tmp_path / "dest", sha256="0" * 64)
    assert tools == []  # never mounted
    assert list((tmp_path / "dest").iterdir()) == []


def test_network_error_is_an_install_error(monkeypatch, tools, tmp_path):
    def offline(url, timeout=None):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(sqlite.urllib.request, "urlopen", offline)
    with pytest.raises(InstallError, match="connexion"):
        install(tmp_path)
    assert tools == []


def test_cancel_stops_the_download_and_leaves_nothing(net, tools, tmp_path):
    with pytest.raises(sqlite.InstallCancelled):
        install(tmp_path, cancelled=lambda: True)
    assert tools == []
    assert list(tmp_path.iterdir()) == []


def test_failed_copy_detaches_and_removes_the_partial_app(monkeypatch, net, tmp_path):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[0] == "ditto":
            Path(cmd[2]).mkdir(parents=True)  # half-copied
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(sqlite.subprocess, "run", fake_run)
    with pytest.raises(InstallError):
        install(tmp_path)
    assert calls[-1][:2] == ["hdiutil", "detach"]
    assert list(tmp_path.iterdir()) == []


def test_install_replaces_an_old_copy(net, tools, tmp_path):
    (tmp_path / APP_NAME / "old").mkdir(parents=True)
    app = install(tmp_path)
    assert not (app / "old").exists()
    assert (app / "Contents").is_dir()


# --- where it is looked for ------------------------------------------------------------------


def test_find_order_bundled_then_data_folder_then_applications(monkeypatch, tmp_path):
    contents = tmp_path / "edupymac.app" / "Contents"
    executable = contents / "MacOS" / "edupymac"
    executable.parent.mkdir(parents=True)
    executable.touch()
    bundled = contents / "Helpers"
    data = tmp_path / "data"
    system = tmp_path / "Applications"
    home = tmp_path / "home"
    monkeypatch.setattr(sys, "executable", str(executable))
    monkeypatch.setattr(sqlite, "data_dir", lambda: data)
    monkeypatch.setattr(sqlite, "SYSTEM_APPLICATIONS", system)
    monkeypatch.setattr(Path, "home", lambda: home)

    assert find_sqlite_browser() is None
    for folder in (home / "Applications", system, data, bundled):
        (folder / APP_NAME).mkdir(parents=True)
        assert find_sqlite_browser() == folder / APP_NAME


# --- the progress dialog ---------------------------------------------------------------------


@pytest.fixture
def launched(monkeypatch):
    apps = []
    monkeypatch.setattr(sqlite, "launch_sqlite_browser", lambda app=None: apps.append(app))
    return apps


@pytest.fixture
def error_boxes(monkeypatch):
    errors = []
    monkeypatch.setattr(
        sqlite, "show_sqlite_browser_missing", lambda parent, error="": errors.append(error)
    )
    return errors


def test_dialog_installs_off_the_ui_thread_then_launches(
    monkeypatch, qtbot, tmp_path, launched, error_boxes
):
    seen = {}

    def fake_install(dest, progress=None, cancelled=None):
        seen["thread"] = threading.current_thread()
        progress(50, 200)
        progress(200, 200)
        return Path(dest) / APP_NAME

    monkeypatch.setattr(sqlite, "install_sqlite_browser", fake_install)
    dialog = SqliteInstallDialog(None, dest=tmp_path)
    qtbot.addWidget(dialog)
    assert dialog.labelText() == "Installation de DB Browser for SQLite…"
    assert dialog.windowModality() == Qt.WindowModality.NonModal
    with qtbot.waitSignal(dialog.installed, timeout=5000) as blocker:
        dialog.start()
        assert dialog.isVisible()
    assert seen["thread"] is not threading.main_thread()
    assert blocker.args == [str(tmp_path / APP_NAME)]
    assert launched == [tmp_path / APP_NAME]
    assert error_boxes == []
    assert dialog.maximum() == 200 and dialog.value() == 200
    assert not dialog.isVisible()


def test_dialog_failure_shows_the_error_and_launches_nothing(
    monkeypatch, qtbot, tmp_path, launched, error_boxes
):
    def failing(dest, progress=None, cancelled=None):
        raise InstallError("pas de réseau")

    monkeypatch.setattr(sqlite, "install_sqlite_browser", failing)
    dialog = SqliteInstallDialog(None, dest=tmp_path)
    qtbot.addWidget(dialog)
    dialog.start()
    qtbot.waitUntil(lambda: error_boxes == ["pas de réseau"], timeout=5000)
    assert launched == []
    assert not dialog.isVisible()


def test_dialog_cancel_interrupts_silently_and_can_start_again(
    monkeypatch, qtbot, tmp_path, launched, error_boxes
):
    started = threading.Event()

    def slow(dest, progress=None, cancelled=None):
        started.set()
        while not cancelled():
            pass
        raise sqlite.InstallCancelled

    monkeypatch.setattr(sqlite, "install_sqlite_browser", slow)
    dialog = SqliteInstallDialog(None, dest=tmp_path)
    qtbot.addWidget(dialog)
    dialog.start()
    qtbot.waitUntil(started.is_set, timeout=5000)
    button = dialog.findChild(QPushButton)
    assert button.text() == "Annuler"
    button.click()
    qtbot.waitUntil(lambda: not dialog.is_running(), timeout=5000)
    assert launched == [] and error_boxes == []

    monkeypatch.setattr(
        sqlite, "install_sqlite_browser", lambda dest, progress=None, cancelled=None: dest
    )
    with qtbot.waitSignal(dialog.installed, timeout=5000):
        dialog.start()  # a fresh run is not seen as cancelled
    assert launched == [tmp_path]


def test_failure_box_explains_and_still_offers_the_download(monkeypatch):
    seen = {}

    def fake_exec(box):
        seen["info"] = box.informativeText()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    sqlite.show_sqlite_browser_missing(None, "pas de réseau")
    assert seen["info"].startswith("L'installation automatique a échoué : pas de réseau")
    assert "sqlitebrowser.org" in seen["info"]
