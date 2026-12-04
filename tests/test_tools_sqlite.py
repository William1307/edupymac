from pathlib import Path

from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import QMessageBox

from edupymac.tools import sqlite
from edupymac.tools.sqlite import (
    SQLITE_DOWNLOAD_URL,
    find_sqlite_browser,
    launch_sqlite_browser,
    show_sqlite_browser_missing,
)

APP_NAME = "DB Browser for SQLite.app"


def test_download_url():
    assert SQLITE_DOWNLOAD_URL == "https://sqlitebrowser.org/dl/"


def test_find_returns_app_in_given_dir(tmp_path):
    (tmp_path / "empty").mkdir()
    apps = tmp_path / "apps"
    (apps / APP_NAME).mkdir(parents=True)
    found = find_sqlite_browser([tmp_path / "empty", apps])
    assert found == apps / APP_NAME


def test_find_returns_none_when_missing(tmp_path):
    assert find_sqlite_browser([tmp_path]) is None


def test_find_defaults_to_applications_folders(monkeypatch, tmp_path):
    home = tmp_path / "home"
    (home / "Applications" / APP_NAME).mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(sqlite, "SYSTEM_APPLICATIONS", tmp_path / "nothing")
    monkeypatch.setattr(sqlite, "data_dir", lambda: tmp_path / "data")
    assert find_sqlite_browser() == home / "Applications" / APP_NAME


def _record_detached(monkeypatch):
    calls = []

    def fake(program, args):
        calls.append((program, list(args)))
        return True, 1234

    monkeypatch.setattr(QProcess, "startDetached", staticmethod(fake))
    return calls


def test_launch_builds_open_command_with_db(monkeypatch, tmp_path):
    calls = _record_detached(monkeypatch)
    app = tmp_path / APP_NAME
    app.mkdir()
    assert launch_sqlite_browser("/data/base.db", app=app) is True
    assert calls == [("open", ["-a", str(app), "/data/base.db"])]


def test_launch_without_db(monkeypatch, tmp_path):
    calls = _record_detached(monkeypatch)
    app = tmp_path / APP_NAME
    app.mkdir()
    assert launch_sqlite_browser(app=app) is True
    assert calls == [("open", ["-a", str(app)])]


def test_launch_returns_false_when_app_missing(monkeypatch, tmp_path):
    calls = _record_detached(monkeypatch)
    monkeypatch.setattr(sqlite, "find_sqlite_browser", lambda *a, **k: None)
    assert launch_sqlite_browser("/data/base.db") is False
    assert calls == []


def test_launch_finds_app_itself(monkeypatch, tmp_path):
    calls = _record_detached(monkeypatch)
    app = tmp_path / APP_NAME
    monkeypatch.setattr(sqlite, "find_sqlite_browser", lambda *a, **k: app)
    assert launch_sqlite_browser() is True
    assert calls == [("open", ["-a", str(app)])]


def test_missing_dialog_offers_download(monkeypatch, qtbot):
    opened = []
    monkeypatch.setattr(
        sqlite.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    captured = {}

    def fake_exec(box):
        captured["text"] = box.text() + box.informativeText()
        captured["buttons"] = [b.text() for b in box.buttons()]
        next(b for b in box.buttons() if "Télécharger" in b.text()).click()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    show_sqlite_browser_missing(None)
    assert "DB Browser for SQLite" in captured["text"]
    assert any("Télécharger" in b for b in captured["buttons"])
    assert opened == [SQLITE_DOWNLOAD_URL]
