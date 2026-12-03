import stat

import pytest
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton

from edupymac.tools import jupyter
from edupymac.tools.jupyter import JupyterDialog, JupyterServer

FAKE_SERVER_BODY = """\
case "$1" in
  -c)
    if [ "$FAKE_NOTEBOOK" = "missing" ]; then exit 1; fi
    exit 0 ;;
  -m)
    echo "[I] Serving notebooks from local directory: $4"
    echo "[I] Jupyter Notebook is running at:"
    echo "[I] http://localhost:8899/tree?token=abc123"
    echo "ARGS: $@"
    exec sleep 30 ;;
esac
"""


def make_script(path, body: str):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def fake_python(tmp_path):
    return make_script(tmp_path / "python", FAKE_SERVER_BODY)


@pytest.fixture
def missing_python(tmp_path, monkeypatch):
    path = make_script(tmp_path / "python-nojupyter", FAKE_SERVER_BODY)
    monkeypatch.setenv("FAKE_NOTEBOOK", "missing")
    return path


@pytest.fixture
def server(fake_python):
    srv = JupyterServer(fake_python)
    yield srv
    srv.stop()


# --- server -----------------------------------------------------------------


def test_is_installed_true(fake_python):
    assert JupyterServer(fake_python).is_installed() is True


def test_is_installed_false(missing_python):
    assert JupyterServer(missing_python).is_installed() is False


def test_is_installed_false_when_python_missing(tmp_path):
    assert JupyterServer(str(tmp_path / "nope")).is_installed() is False


def test_start_emits_started_with_url(qtbot, server, tmp_path):
    chunks = []
    server.output.connect(chunks.append)
    with qtbot.waitSignal(server.started, timeout=10000) as blocker:
        assert server.start(tmp_path) is True
    assert blocker.args == ["http://localhost:8899/tree?token=abc123"]
    assert server.is_running()
    qtbot.waitUntil(lambda: "--notebook-dir" in "".join(chunks), timeout=10000)
    assert f"-m notebook --notebook-dir {tmp_path}" in "".join(chunks)


def test_started_emitted_only_once(qtbot, server, tmp_path):
    urls = []
    server.started.connect(urls.append)
    server.start(tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=10000)
    qtbot.wait(200)
    assert len(urls) == 1


def test_start_twice_returns_false(qtbot, server, tmp_path):
    with qtbot.waitSignal(server.started, timeout=10000):
        server.start(tmp_path)
    assert server.start(tmp_path) is False


def test_start_fails_for_missing_python(qtbot, tmp_path):
    srv = JupyterServer(str(tmp_path / "nope"))
    assert srv.start(tmp_path) is False
    assert not srv.is_running()


def test_stop_emits_stopped(qtbot, server, tmp_path):
    with qtbot.waitSignal(server.started, timeout=10000):
        server.start(tmp_path)
    with qtbot.waitSignal(server.stopped, timeout=10000):
        server.stop()
    assert not server.is_running()


def test_stop_when_not_running_is_harmless(server):
    server.stop()
    assert not server.is_running()


def test_stopped_emitted_when_process_dies_by_itself(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "http://localhost:1/?token=t"\nsleep 0.3\n')
    srv = JupyterServer(python)
    with qtbot.waitSignal(srv.stopped, timeout=10000):
        srv.start(tmp_path)


# --- dialog -----------------------------------------------------------------


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr(
        jupyter.QDesktopServices, "openUrl", lambda url: urls.append(url.toString())
    )
    return urls


def make_dialog(qtbot, server, python, folder):
    dialog = JupyterDialog(server, python, folder)
    qtbot.addWidget(dialog)
    return dialog


def button(dialog, text):
    return next(b for b in dialog.findChildren(QPushButton) if b.text() == text)


def status_text(dialog):
    return dialog.findChild(QLabel, "status").text()


def test_dialog_french_labels(qtbot, server, fake_python, tmp_path):
    dialog = make_dialog(qtbot, server, fake_python, tmp_path)
    assert dialog.windowTitle() == "Jupyter"
    labels = {label.text() for label in dialog.findChildren(QLabel)}
    assert "Dossier de travail" in labels
    texts = {b.text() for b in dialog.findChildren(QPushButton)}
    assert {"Choisir…", "Démarrer le serveur Jupyter", "Installation"} <= texts
    assert dialog.findChild(QLineEdit).text() == str(tmp_path)


def test_dialog_start_stop_toggle(qtbot, server, fake_python, tmp_path, opened):
    dialog = make_dialog(qtbot, server, fake_python, tmp_path)
    start = button(dialog, "Démarrer le serveur Jupyter")
    assert "arrêté" in status_text(dialog).lower()
    start.click()
    qtbot.waitUntil(lambda: "token=abc123" in status_text(dialog), timeout=10000)
    assert start.text() == "Arrêter le serveur"
    assert "http://localhost:8899/tree?token=abc123" in status_text(dialog)
    assert opened == ["http://localhost:8899/tree?token=abc123"]
    start.click()
    qtbot.waitUntil(lambda: start.text() == "Démarrer le serveur Jupyter", timeout=10000)
    assert "arrêté" in status_text(dialog).lower()
    assert not server.is_running()


def test_dialog_uses_working_folder_field(qtbot, server, fake_python, tmp_path, opened):
    work = tmp_path / "cours"
    work.mkdir()
    dialog = make_dialog(qtbot, server, fake_python, tmp_path)
    dialog.findChild(QLineEdit).setText(str(work))
    chunks = []
    server.output.connect(chunks.append)
    button(dialog, "Démarrer le serveur Jupyter").click()
    qtbot.waitUntil(lambda: "--notebook-dir" in "".join(chunks), timeout=10000)
    assert f"--notebook-dir {work}" in "".join(chunks)


def test_dialog_refuses_to_start_when_not_installed(qtbot, missing_python, tmp_path, opened):
    srv = JupyterServer(missing_python)
    dialog = make_dialog(qtbot, srv, missing_python, tmp_path)
    button(dialog, "Démarrer le serveur Jupyter").click()
    assert not srv.is_running()
    assert "Installation" in status_text(dialog)
    assert opened == []


def test_dialog_installation_installs_notebook(qtbot, server, tmp_path):
    python = make_script(tmp_path / "pyinstall", 'echo "ARGS: $@"\n')
    srv = JupyterServer(python)
    dialog = make_dialog(qtbot, srv, python, tmp_path)
    relayed = []
    dialog.output.connect(relayed.append)
    button(dialog, "Installation").click()
    qtbot.waitUntil(lambda: "notebook" in "".join(relayed), timeout=10000)
    assert "-m pip install notebook" in "".join(relayed)
    qtbot.waitUntil(lambda: button(dialog, "Installation").isEnabled(), timeout=10000)


def test_dialog_installation_button_disabled_while_installing(qtbot, server, tmp_path):
    python = make_script(tmp_path / "pyslow", "sleep 0.5\n")
    dialog = make_dialog(qtbot, JupyterServer(python), python, tmp_path)
    install = button(dialog, "Installation")
    install.click()
    assert not install.isEnabled()
    qtbot.waitUntil(install.isEnabled, timeout=10000)


def test_choose_folder_updates_field(qtbot, server, fake_python, tmp_path, monkeypatch):
    chosen = tmp_path / "autre"
    chosen.mkdir()
    monkeypatch.setattr(
        jupyter.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(chosen))
    )
    dialog = make_dialog(qtbot, server, fake_python, tmp_path)
    button(dialog, "Choisir…").click()
    assert dialog.findChild(QLineEdit).text() == str(chosen)
