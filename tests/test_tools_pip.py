import stat

import pytest

from edupymac.tools import pip
from edupymac.tools.pip import InstallModuleDialog, PipInstaller


def make_script(path, body: str):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def echo_python(tmp_path):
    """A fake python that prints its arguments and exits 0."""
    return make_script(tmp_path / "python", 'echo "ARGS: $@"\n')


def run_install(qtbot, installer, *args, **kwargs):
    chunks = []
    installer.output.connect(chunks.append)
    with qtbot.waitSignal(installer.finished, timeout=10000) as blocker:
        installer.install(*args, **kwargs)
    return blocker.args[0], "".join(chunks)


def test_builds_plain_command(qtbot, echo_python):
    ok, log = run_install(qtbot, PipInstaller(echo_python), ["numpy", "pandas"])
    assert ok is True
    assert "ARGS: -m pip install numpy pandas" in log


def test_adds_proxy_and_upgrade(qtbot, echo_python):
    _ok, log = run_install(
        qtbot, PipInstaller(echo_python), ["numpy"], proxy="http://p:3128", upgrade=True
    )
    assert "-m pip install numpy --proxy http://p:3128 --upgrade" in log


def test_finished_false_on_nonzero_exit(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "boom"\nexit 3\n')
    ok, log = run_install(qtbot, PipInstaller(python), ["x"])
    assert ok is False
    assert "boom" in log


def test_streams_output_as_it_arrives(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "echo un\nsleep 0.3\necho deux\n")
    installer = PipInstaller(python)
    chunks = []
    installer.output.connect(chunks.append)
    with qtbot.waitSignal(installer.finished, timeout=10000):
        installer.install(["x"])
    assert len(chunks) >= 2
    assert "".join(chunks).split() == ["un", "deux"]


def test_is_running(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "sleep 0.3\n")
    installer = PipInstaller(python)
    assert not installer.is_running()
    with qtbot.waitSignal(installer.finished, timeout=10000):
        installer.install(["x"])
        assert installer.is_running()
    assert not installer.is_running()


def test_cancel_stops_process(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "sleep 30\n")
    installer = PipInstaller(python)
    with qtbot.waitSignal(installer.finished, timeout=10000) as blocker:
        installer.install(["x"])
        qtbot.waitUntil(installer.is_running)
        installer.cancel()
    assert blocker.args == [False]
    assert not installer.is_running()


def test_falls_back_to_uv_when_pip_missing(qtbot, tmp_path, monkeypatch):
    python = make_script(
        tmp_path / "python", 'echo "/x/python: No module named pip" >&2\nexit 1\n'
    )
    uv = make_script(tmp_path / "uv", 'echo "UV: $@"\n')
    monkeypatch.setattr(pip.shutil, "which", lambda name: uv if name == "uv" else None)
    ok, log = run_install(qtbot, PipInstaller(python), ["numpy"], proxy="http://p", upgrade=True)
    assert ok is True
    assert f"UV: pip install --python {python} numpy --proxy http://p --upgrade" in log


def test_no_pip_and_no_uv_gives_french_error(qtbot, tmp_path, monkeypatch):
    python = make_script(tmp_path / "python", 'echo "No module named pip"\nexit 1\n')
    monkeypatch.setattr(pip.shutil, "which", lambda name: None)
    ok, log = run_install(qtbot, PipInstaller(python), ["numpy"])
    assert ok is False
    assert "pip" in log and "uv" in log
    assert "introuvable" in log or "n'est pas disponible" in log


def test_missing_python_executable_reports_failure(qtbot, tmp_path):
    ok, log = run_install(qtbot, PipInstaller(str(tmp_path / "nope")), ["x"])
    assert ok is False
    assert log.strip() != ""


def test_install_while_running_is_ignored(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "sleep 0.3\n")
    installer = PipInstaller(python)
    done = []
    installer.finished.connect(done.append)
    installer.install(["a"])
    installer.install(["b"])
    qtbot.waitUntil(lambda: len(done) == 1, timeout=10000)
    qtbot.wait(100)
    assert done == [True]


# --- dialog -----------------------------------------------------------------


def make_dialog(qtbot, python):
    dialog = InstallModuleDialog(python)
    qtbot.addWidget(dialog)
    return dialog


def test_dialog_french_labels(qtbot, echo_python):
    dialog = make_dialog(qtbot, echo_python)
    assert dialog.windowTitle() == "Installation d'un nouveau module"
    from PyQt6.QtWidgets import QLabel, QPushButton

    labels = {label.text() for label in dialog.findChildren(QLabel)}
    assert "Nom du module" in labels
    assert "Proxy (facultatif)" in labels
    buttons = {b.text() for b in dialog.findChildren(QPushButton)}
    assert {"Installer", "Fermer"} <= buttons


def _button(dialog, text):
    from PyQt6.QtWidgets import QPushButton

    return next(b for b in dialog.findChildren(QPushButton) if b.text() == text)


def _fields(dialog):
    from PyQt6.QtWidgets import QLineEdit

    edits = dialog.findChildren(QLineEdit)
    return edits[0], edits[1]


def test_dialog_installs_and_relays_output(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "ARGS: $@"\n')
    dialog = make_dialog(qtbot, python)
    name, proxy = _fields(dialog)
    name.setText("numpy  pandas")
    relayed = []
    dialog.output.connect(relayed.append)
    _button(dialog, "Installer").click()
    qtbot.waitUntil(lambda: "pandas" in "".join(relayed), timeout=10000)
    assert "-m pip install numpy pandas" in "".join(relayed)
    from PyQt6.QtWidgets import QPlainTextEdit

    log = dialog.findChild(QPlainTextEdit)
    assert "pandas" in log.toPlainText()


def test_dialog_passes_proxy(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "ARGS: $@"\n')
    dialog = make_dialog(qtbot, python)
    name, proxy = _fields(dialog)
    name.setText("numpy")
    proxy.setText("http://p:3128")
    relayed = []
    dialog.output.connect(relayed.append)
    _button(dialog, "Installer").click()
    qtbot.waitUntil(lambda: "--proxy" in "".join(relayed), timeout=10000)
    assert "--proxy http://p:3128" in "".join(relayed)


def test_dialog_disables_installer_while_running(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "sleep 0.5\n")
    dialog = make_dialog(qtbot, python)
    name, _proxy = _fields(dialog)
    name.setText("numpy")
    button = _button(dialog, "Installer")
    button.click()
    assert not button.isEnabled()
    qtbot.waitUntil(button.isEnabled, timeout=10000)


def test_dialog_ignores_empty_name(qtbot, echo_python):
    dialog = make_dialog(qtbot, echo_python)
    relayed = []
    dialog.output.connect(relayed.append)
    button = _button(dialog, "Installer")
    button.click()
    assert button.isEnabled()
    assert dialog._installer.is_running() is False
