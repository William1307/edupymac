"""Outils behaviour that mutation testing found unpinned (see the round-2 hardening PR)."""

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QLineEdit, QPlainTextEdit, QPushButton
from test_tools_pip import make_script

from edupymac.tools import jupyter, pip
from edupymac.tools.jupyter import JupyterDialog, JupyterServer
from edupymac.tools.pip import InstallModuleDialog, PipInstaller

WAIT_MS = 10_000


def collect(qtbot, installer, start):
    chunks: list[str] = []
    installer.output.connect(chunks.append)
    with qtbot.waitSignal(installer.finished, timeout=WAIT_MS) as blocker:
        start()
    return blocker.args[0], "".join(chunks)


def pid_dead(pid_file: Path) -> bool:
    try:
        os.kill(int(pid_file.read_text()), 0)
    except ProcessLookupError:
        return True
    return False


def slow_python(tmp_path, name="python"):
    """A fake python that writes its pid, then waits; returns (path, pid file)."""
    pid_file = tmp_path / f"{name}.pid"
    return make_script(tmp_path / name, f'echo $$ > "{pid_file}"\nexec sleep 30\n'), pid_file


# --- PipInstaller -------------------------------------------------------------------------


def test_invalid_utf8_output_is_replaced_not_lost(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "printf 'a\\377b\\n'\n")
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is True and log == "a�b\n"


def test_trailing_cut_character_is_flushed_when_pip_ends(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "printf 'fin\\303'\n")
    installer = PipInstaller(python)
    _ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert log == "fin�"


def test_cancel_kills_pip_and_says_so(qtbot, tmp_path):
    python, pid_file = slow_python(tmp_path)
    installer = PipInstaller(python)
    installer.install(["x"])
    qtbot.waitUntil(pid_file.exists, timeout=WAIT_MS)
    chunks = []
    installer.output.connect(chunks.append)
    with qtbot.waitSignal(installer.finished, timeout=WAIT_MS) as blocker:
        installer.cancel()
    assert blocker.args == [False]
    assert chunks == ["\nInstallation annulée.\n"]
    qtbot.waitUntil(lambda: pid_dead(pid_file), timeout=WAIT_MS)


def test_install_while_a_cancel_is_ending_is_ignored(qtbot, tmp_path):
    python, pid_file = slow_python(tmp_path)
    installer = PipInstaller(python)
    installer.install(["x"])
    qtbot.waitUntil(pid_file.exists, timeout=WAIT_MS)

    def cancel_then_install():
        installer.cancel()
        installer.install(["autre"])  # still running until ``finished``: ignored

    ok, log = collect(qtbot, installer, cancel_then_install)
    assert ok is False and log == "\nInstallation annulée.\n"


def test_install_after_a_cancel_runs_normally(qtbot, tmp_path):
    python, pid_file = slow_python(tmp_path)
    installer = PipInstaller(python)
    installer.install(["x"])
    qtbot.waitUntil(pid_file.exists, timeout=WAIT_MS)
    collect(qtbot, installer, installer.cancel)
    installer._python = make_script(tmp_path / "python-ok", "echo ok\n")
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is True and log == "ok\n"


def test_cancel_from_an_output_slot_as_pip_ends_reports_once(qtbot, tmp_path):
    installer = PipInstaller(make_script(tmp_path / "python", "printf 'fin\\303'\n"))
    done = []
    installer.finished.connect(done.append)
    installer.output.connect(lambda text: installer.cancel() if "�" in text else None)
    with qtbot.waitSignal(installer.finished, timeout=WAIT_MS):
        installer.install(["x"])
    assert done == [False]  # a second ``finished`` would come in the same call stack


NO_PIP_ERROR = (
    "\nErreur : pip est introuvable pour cet interpréteur Python et uv n'est pas installé.\n"
)


def test_no_pip_and_no_uv_gives_the_exact_error_every_time(qtbot, tmp_path, monkeypatch):
    python = make_script(tmp_path / "python", "echo 'No module named pip'\nexit 1\n")
    monkeypatch.setattr(pip.shutil, "which", lambda name: None)
    installer = PipInstaller(python)
    for _ in range(2):  # the second run must not remember having tried uv
        ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
        assert ok is False and log == "No module named pip\n" + NO_PIP_ERROR


def fake_uv(tmp_path, body="echo uv\n"):
    calls = tmp_path / "uv-calls.txt"
    return make_script(tmp_path / "uv", f'echo "$@" >> "{calls}"\n{body}'), calls


def test_uv_fallback_announces_itself(qtbot, tmp_path, monkeypatch):
    python = make_script(tmp_path / "python", "echo 'No module named pip'\nexit 1\n")
    uv, _calls = fake_uv(tmp_path)
    monkeypatch.setattr(pip.shutil, "which", lambda name: uv)
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is True
    assert log == "No module named pip\n\npip n'est pas disponible : installation avec uv.\nuv\n"


def test_uv_saying_no_pip_too_is_not_retried_forever(qtbot, tmp_path, monkeypatch):
    python = make_script(tmp_path / "python", "echo 'No module named pip'\nexit 1\n")
    uv, calls = fake_uv(tmp_path, "echo 'No module named pip'\nexit 1\n")
    monkeypatch.setattr(pip.shutil, "which", lambda name: uv)
    installer = PipInstaller(python)
    ok, _log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is False
    assert len(calls.read_text().splitlines()) == 1


def test_an_ordinary_pip_failure_never_falls_back_to_uv(qtbot, tmp_path, monkeypatch):
    marker = tmp_path / "second-run"
    python = make_script(
        tmp_path / "python",
        f'if [ -f "{marker}" ]; then echo "ERROR: rien"; exit 1; fi\n'
        f'touch "{marker}"\necho "No module named pip"\nexit 1\n',
    )
    uv, calls = fake_uv(tmp_path)
    which = {"uv": None}
    monkeypatch.setattr(pip.shutil, "which", lambda name: which[name])
    installer = PipInstaller(python)
    collect(qtbot, installer, lambda: installer.install(["x"]))  # pip missing, no uv yet
    which["uv"] = uv
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is False and log == "ERROR: rien\n"  # the earlier log is not reused
    assert not calls.exists()


def test_missing_python_gives_the_exact_error(qtbot, tmp_path):
    missing = str(tmp_path / "absent")
    installer = PipInstaller(missing)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is False and log == f"Erreur : impossible de lancer {missing}.\n"


# --- InstallModuleDialog ------------------------------------------------------------------


@pytest.fixture
def pip_dialog(qtbot, tmp_path):
    def make(python):
        dialog = InstallModuleDialog(python)
        qtbot.addWidget(dialog)
        return dialog

    return make


def pip_button(dialog, text):
    return next(b for b in dialog.findChildren(QPushButton) if b.text() == text)


def log_text(dialog):
    return dialog.findChild(QPlainTextEdit).toPlainText()


def run_dialog_install(qtbot, dialog, name="numpy"):
    dialog.findChildren(QLineEdit)[0].setText(name)
    with qtbot.waitSignal(dialog._installer.finished, timeout=WAIT_MS):
        pip_button(dialog, "Installer").click()


def test_pip_dialog_widgets(pip_dialog, tmp_path):
    dialog = pip_dialog(make_script(tmp_path / "python", "exit 0\n"))
    assert dialog.findChildren(QLineEdit)[0].placeholderText() == "ex. : numpy pandas"
    assert dialog.findChild(QPlainTextEdit).isReadOnly()
    assert pip_button(dialog, "Installer").isDefault()  # Entrée lance l'installation


@pytest.mark.parametrize(
    ("body", "message"),
    [("echo ok\n", "\nInstallation terminée.\n"), ("exit 1\n", "\nL'installation a échoué.\n")],
)
def test_pip_dialog_reports_the_outcome(qtbot, pip_dialog, tmp_path, body, message):
    dialog = pip_dialog(make_script(tmp_path / "python", body))
    run_dialog_install(qtbot, dialog)
    assert log_text(dialog).endswith(message)
    assert log_text(dialog).count(message.strip()) == 1


def test_pip_dialog_output_goes_to_the_end_after_a_click_in_the_log(qtbot, pip_dialog, tmp_path):
    mark = tmp_path / "second"
    body = f'if [ -f "{mark}" ]; then echo deux; else touch "{mark}"; echo un; fi\n'
    dialog = pip_dialog(make_script(tmp_path / "python", body))
    run_dialog_install(qtbot, dialog)
    log = dialog.findChild(QPlainTextEdit)
    cursor = log.textCursor()
    cursor.movePosition(cursor.MoveOperation.Start)
    log.setTextCursor(cursor)
    run_dialog_install(qtbot, dialog)
    done = "\nInstallation terminée.\n"
    assert log.toPlainText() == f"un\n{done}deux\n{done}"


def test_pip_dialog_close_button_closes(qtbot, pip_dialog, tmp_path):
    dialog = pip_dialog(make_script(tmp_path / "python", "exit 0\n"))
    dialog.show()
    qtbot.waitExposed(dialog)
    pip_button(dialog, "Fermer").click()
    assert not dialog.isVisible()


def test_pip_dialog_closing_during_install_kills_pip(qtbot, pip_dialog, tmp_path):
    python, pid_file = slow_python(tmp_path)
    dialog = pip_dialog(python)
    dialog.show()
    dialog.findChildren(QLineEdit)[0].setText("numpy")
    pip_button(dialog, "Installer").click()
    qtbot.waitUntil(pid_file.exists, timeout=WAIT_MS)
    with qtbot.waitSignal(dialog._installer.finished, timeout=WAIT_MS):
        dialog.done(0)
    assert not dialog.isVisible()
    qtbot.waitUntil(lambda: pid_dead(pid_file), timeout=WAIT_MS)


# --- JupyterServer ------------------------------------------------------------------------


def jupyter_python(tmp_path, body, name="python"):
    return make_script(tmp_path / name, f'if [ "$1" = "-c" ]; then exit 0; fi\n{body}')


@pytest.fixture
def servers():
    made = []
    yield made
    for srv in made:
        srv.stop()


def server_for(servers, python):
    srv = JupyterServer(python)
    servers.append(srv)
    output: list[str] = []
    srv.output.connect(output.append)
    urls: list[str] = []
    srv.started.connect(urls.append)
    return srv, output, urls


def test_url_printed_on_stderr_is_found(qtbot, servers, tmp_path):
    srv, _output, urls = server_for(
        servers, jupyter_python(tmp_path, "echo http://localhost:1/err >&2\nexec sleep 30\n")
    )
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: urls == ["http://localhost:1/err"], timeout=WAIT_MS)


def test_failed_start_leaves_the_server_stopped(servers, tmp_path):
    srv, _output, _urls = server_for(servers, str(tmp_path / "absent"))
    assert srv.start(tmp_path) is False
    assert not srv.is_running()


def test_is_installed_tries_importing_notebook_quietly(tmp_path, capfd):
    python = make_script(
        tmp_path / "python",
        'echo BRUIT\necho BRUIT >&2\n[ "$1" = "-c" ] && [ "$2" = "import notebook" ]\n',
    )
    assert JupyterServer(python).is_installed() is True
    captured = capfd.readouterr()
    assert "BRUIT" not in captured.out + captured.err


def test_server_never_opens_a_browser_itself(qtbot, servers, tmp_path):
    srv, output, _urls = server_for(
        servers, jupyter_python(tmp_path, 'echo "ARGS: $@"\nexec sleep 30\n')
    )
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: "ARGS" in "".join(output), timeout=WAIT_MS)
    assert "".join(output).split()[-1] == "--no-browser"


def test_restart_reports_the_new_url_not_the_old_log(qtbot, servers, tmp_path):
    mark = tmp_path / "second"
    python = jupyter_python(
        tmp_path,
        f'if [ -f "{mark}" ]; then echo debut; sleep 0.3; echo http://localhost:1/b\n'
        f'else touch "{mark}"; echo http://localhost:1/a; fi\nexec sleep 30\n',
    )
    srv, _output, urls = server_for(servers, python)
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    srv.stop()
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 2, timeout=WAIT_MS)
    assert urls == ["http://localhost:1/a", "http://localhost:1/b"]


def test_stop_asks_politely_first(qtbot, servers, tmp_path):
    python = jupyter_python(
        tmp_path,
        "trap 'echo TERM recu; exit 0' TERM\necho http://localhost:1/x\n"
        "while :; do sleep 0.05; done\n",
    )
    srv, output, urls = server_for(servers, python)
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    srv.stop()
    assert not srv.is_running()  # stop() waits for the end
    assert "TERM recu" in "".join(output)
    assert "" not in output  # the final flush emits nothing when nothing is left


def test_stop_kills_a_server_that_ignores_sigterm(qtbot, servers, tmp_path):
    python = jupyter_python(
        tmp_path, "trap '' TERM\necho http://localhost:1/x\nwhile :; do sleep 0.05; done\n"
    )
    srv, _output, urls = server_for(servers, python)
    assert srv.start(tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    srv.stop()  # about 3 s: terminate, then kill
    assert not srv.is_running()


def test_trailing_cut_character_is_flushed_when_the_server_ends(qtbot, servers, tmp_path):
    srv, output, _urls = server_for(servers, jupyter_python(tmp_path, "printf 'fin\\303'\n"))
    with qtbot.waitSignal(srv.stopped, timeout=WAIT_MS):
        assert srv.start(tmp_path)
    assert "".join(output) == "fin�"


# --- JupyterDialog ------------------------------------------------------------------------

START, STOP = "Démarrer le serveur Jupyter", "Arrêter le serveur"


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr(jupyter.QDesktopServices, "openUrl", lambda u: urls.append(u.toString()))
    return urls


@pytest.fixture
def jupyter_dialog(qtbot, servers, tmp_path, opened):
    def make(body="echo http://localhost:1/x\nexec sleep 30\n", python=None):
        python = python or jupyter_python(tmp_path, body)
        srv, _output, _urls = server_for(servers, python)
        dialog = JupyterDialog(srv, python, tmp_path)
        qtbot.addWidget(dialog)
        return dialog, srv

    return make


def status(dialog):
    return dialog.findChild(QLabel, "status").text()


def toggle(dialog):
    return next(b for b in dialog.findChildren(QPushButton) if b.text() in (START, STOP))


def test_jupyter_dialog_status_through_a_whole_session(qtbot, jupyter_dialog, opened):
    dialog, srv = jupyter_dialog("sleep 0.5\necho http://localhost:1/x\nexec sleep 30\n")
    assert status(dialog) == "Serveur arrêté."
    toggle(dialog).click()
    assert status(dialog) == "Démarrage du serveur…"  # until the URL shows up
    assert toggle(dialog).text() == STOP
    qtbot.waitUntil(lambda: opened == ["http://localhost:1/x"], timeout=WAIT_MS)
    assert status(dialog) == "Serveur démarré : http://localhost:1/x"
    assert toggle(dialog).text() == STOP
    toggle(dialog).click()
    assert status(dialog) == "Serveur arrêté." and toggle(dialog).text() == START


def test_jupyter_dialog_opened_on_a_running_server_offers_stop(qtbot, servers, tmp_path):
    python = jupyter_python(tmp_path, "exec sleep 30\n")
    srv, _output, _urls = server_for(servers, python)
    assert srv.start(tmp_path)
    dialog = JupyterDialog(srv, python, tmp_path)
    qtbot.addWidget(dialog)
    assert toggle(dialog).text() == STOP


def test_jupyter_dialog_not_installed_message(jupyter_dialog, tmp_path):
    python = make_script(tmp_path / "python-sans", "exit 1\n")
    dialog, srv = jupyter_dialog(python=python)
    toggle(dialog).click()
    assert status(dialog) == "Jupyter n'est pas installé : cliquez sur Installation."
    assert not srv.is_running()


def test_jupyter_dialog_start_failure_message(jupyter_dialog, tmp_path, monkeypatch):
    dialog, srv = jupyter_dialog(python=str(tmp_path / "absent"))
    monkeypatch.setattr(srv, "is_installed", lambda: True)
    toggle(dialog).click()
    assert status(dialog) == "Impossible de démarrer le serveur Jupyter."
    assert toggle(dialog).text() == START


def test_jupyter_dialog_choose_folder_asks_from_the_current_folder(
    jupyter_dialog, tmp_path, monkeypatch
):
    asked = []

    def fake(parent, caption, folder):
        asked.append((caption, folder))
        return ""  # cancelled

    monkeypatch.setattr(jupyter.QFileDialog, "getExistingDirectory", staticmethod(fake))
    dialog, _srv = jupyter_dialog()
    next(b for b in dialog.findChildren(QPushButton) if b.text() == "Choisir…").click()
    assert asked == [("Dossier de travail", str(tmp_path))]
    assert dialog.findChild(QLineEdit).text() == str(tmp_path)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("sleep 0.3\n", "Jupyter est installé."),
        ("sleep 0.3\nexit 1\n", "L'installation de Jupyter a échoué."),
    ],
)
def test_jupyter_dialog_installation_messages(qtbot, jupyter_dialog, tmp_path, body, message):
    dialog, _srv = jupyter_dialog(python=make_script(tmp_path / "python-pip", body))
    install = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Installation")
    with qtbot.waitSignal(dialog._installer.finished, timeout=WAIT_MS):
        install.click()
        assert status(dialog) == "Installation de notebook en cours…"
    assert status(dialog) == message


def test_jupyter_dialog_url_can_be_selected_and_copied(jupyter_dialog):
    dialog, _srv = jupyter_dialog()
    flags = dialog.findChild(QLabel, "status").textInteractionFlags()
    assert flags & Qt.TextInteractionFlag.TextSelectableByMouse


# --- SQLite ---------------------------------------------------------------------------------


def test_sqlite_missing_message_wording(monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from edupymac.tools import sqlite

    seen = {}

    def fake_exec(box):
        seen["icon"] = box.icon()
        seen["texts"] = (box.text(), box.informativeText())  # macOS ignores the title
        seen["buttons"] = {box.buttonRole(b): b.text() for b in box.buttons()}
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    sqlite.show_sqlite_browser_missing(None)
    assert seen["icon"] == QMessageBox.Icon.Information
    assert seen["texts"] == (
        "DB Browser for SQLite n'est pas installé.",
        "Téléchargez-le sur sqlitebrowser.org, ouvrez l'image disque, puis glissez "
        "« DB Browser for SQLite » dans le dossier Applications.",
    )
    assert seen["buttons"] == {
        QMessageBox.ButtonRole.AcceptRole: "Télécharger…",
        QMessageBox.ButtonRole.RejectRole: "Fermer",
    }


def test_output_panel_uses_a_fixed_pitch_font(qtbot):
    from PyQt6.QtGui import QFontInfo

    from edupymac.tools.output import OutputPanel

    panel = OutputPanel()
    qtbot.addWidget(panel)
    assert QFontInfo(panel.font()).fixedPitch()
