"""Edge cases for the Outils tools: empty input, huge output, long paths, concurrent calls."""

import unicodedata
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QMessageBox
from test_tools_pip import make_script

from edupymac.tools import sqlite
from edupymac.tools.jupyter import JupyterServer
from edupymac.tools.output import OutputPanel
from edupymac.tools.pip import PipInstaller
from edupymac.tools.sqlite import find_sqlite_browser, launch_sqlite_browser

APP_NAME = "DB Browser for SQLite.app"
WAIT_MS = 10_000


def long_dir(base: Path) -> Path:
    folder = base
    for i in range(4):
        folder = folder / f"Dossier très long n°{i} avec des espaces et des accents éèà"
    folder.mkdir(parents=True)
    assert len(str(folder)) > 250
    return folder


def collect(qtbot, emitter, start):
    """Run ``start()`` and return (finished args, joined output) once ``finished`` fires."""
    chunks: list[str] = []
    emitter.output.connect(chunks.append)
    with qtbot.waitSignal(emitter.finished, timeout=WAIT_MS) as blocker:
        start()
    return blocker.args[0], "".join(chunks)


# --- OutputPanel --------------------------------------------------------------------------


@pytest.fixture
def panel(qtbot):
    p = OutputPanel()
    qtbot.addWidget(p)
    p.resize(300, 120)
    p.show()
    return p


def test_output_append_empty_text_changes_nothing(panel):
    panel.append_text("abc")
    panel.append_text("")
    assert panel.toPlainText() == "abc"


def test_output_huge_text_is_kept_whole_and_scrolled_to_the_end(panel):
    text = "".join(f"ligne {i}\n" for i in range(50_000))
    panel.append_text(text)
    assert panel.toPlainText() == text
    bar = panel.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() == bar.maximum()


def test_output_appends_after_user_moved_the_cursor(panel):
    panel.append_text("début\n")
    cursor = panel.textCursor()
    cursor.setPosition(0)
    panel.setTextCursor(cursor)  # the user clicked at the top
    panel.append_text("fin")
    assert panel.toPlainText() == "début\nfin"


def test_output_many_small_appends_keep_their_order(panel):
    for i in range(2000):
        panel.append_text(f"{i},")
    assert panel.toPlainText() == "".join(f"{i}," for i in range(2000))


def test_output_clear_on_empty_panel_and_append_after_clear(panel):
    panel.clear_output()
    assert panel.toPlainText() == ""
    panel.append_text("x")
    panel.clear_output()
    panel.append_text("y")
    assert panel.toPlainText() == "y"


@pytest.mark.parametrize("points", [8, 40, 72])
def test_output_font_size_bounds(panel, points):
    panel.set_font_size(points)
    assert panel.font().pointSize() == points


def test_output_font_size_zero_keeps_a_usable_font(panel):
    panel.set_font_size(12)
    panel.set_font_size(0)  # Qt ignores non-positive sizes
    assert panel.font().pointSize() == 12


# --- sqlite ------------------------------------------------------------------------------


def test_find_with_no_folders_finds_nothing():
    assert find_sqlite_browser([]) is None


def test_find_prefers_the_first_folder(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    (first / APP_NAME).mkdir(parents=True)
    (second / APP_NAME).mkdir(parents=True)
    assert find_sqlite_browser([second, first]) == second / APP_NAME
    assert find_sqlite_browser([first, second]) == first / APP_NAME


def test_find_in_a_long_folder_given_as_text(tmp_path):
    folder = long_dir(tmp_path)
    (folder / APP_NAME).mkdir()
    assert find_sqlite_browser([str(folder)]) == folder / APP_NAME


def test_find_ignores_a_folder_that_does_not_exist(tmp_path):
    (tmp_path / APP_NAME).mkdir()
    assert find_sqlite_browser([tmp_path / "absent", tmp_path]) == tmp_path / APP_NAME


@pytest.fixture
def detached(monkeypatch):
    calls = []

    def fake(program, args):
        calls.append((program, list(args)))
        return True, 1234

    monkeypatch.setattr(sqlite.QProcess, "startDetached", fake)
    return calls


def test_launch_with_an_empty_db_path_opens_the_app_alone(detached, tmp_path):
    assert launch_sqlite_browser("", app=tmp_path / APP_NAME) is True
    assert detached == [("open", ["-a", str(tmp_path / APP_NAME)])]


def test_launch_passes_a_long_db_path_as_one_argument(detached, tmp_path):
    db = str(long_dir(tmp_path) / "ma base de données.db")
    assert launch_sqlite_browser(db, app=tmp_path / APP_NAME) is True
    assert detached == [("open", ["-a", str(tmp_path / APP_NAME), db])]


def test_launch_reports_false_when_open_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(sqlite.QProcess, "startDetached", lambda p, a: (False, 0))
    assert launch_sqlite_browser(None, app=tmp_path / APP_NAME) is False


def test_missing_dialog_close_button_opens_nothing(monkeypatch):
    opened = []
    monkeypatch.setattr(sqlite.QDesktopServices, "openUrl", lambda url: opened.append(url))

    def fake_exec(box):
        # Look the button up by role, never by position.
        next(
            b for b in box.buttons() if box.buttonRole(b) == QMessageBox.ButtonRole.RejectRole
        ).click()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    sqlite.show_sqlite_browser_missing(None)
    assert opened == []


def test_missing_dialog_dismissed_without_a_button_opens_nothing(monkeypatch):
    opened = []
    monkeypatch.setattr(sqlite.QDesktopServices, "openUrl", lambda url: opened.append(url))
    monkeypatch.setattr(QMessageBox, "exec", lambda box: 0)  # Esc / closed window
    sqlite.show_sqlite_browser_missing(None)
    assert opened == []


# --- PipInstaller ------------------------------------------------------------------------


def test_install_with_no_names_lets_pip_report_the_error(qtbot, tmp_path):
    python = make_script(
        tmp_path / "python",
        'if [ "$#" -le 3 ]; then\n'
        '  echo "ERROR: You must give at least one requirement"; exit 1\n'
        "fi\n",
    )
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install([]))
    assert ok is False
    assert "at least one requirement" in log


def test_install_with_an_empty_proxy_adds_no_proxy_flag(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "ARGS: $@"\n')
    installer = PipInstaller(python)
    _ok, log = collect(qtbot, installer, lambda: installer.install(["x"], proxy=""))
    assert "--proxy" not in log
    assert "ARGS: -m pip install x" in log


def test_install_names_are_never_split_or_shell_expanded(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'for a in "$@"; do echo "[$a]"; done\n')
    installer = PipInstaller(python)
    _ok, log = collect(qtbot, installer, lambda: installer.install(["numpy>=1.0", "a b", "$HOME"]))
    assert "[numpy>=1.0]" in log and "[a b]" in log and "[$HOME]" in log


def test_install_with_a_python_in_a_long_path(qtbot, tmp_path):
    python = make_script(long_dir(tmp_path) / "python 3", "echo ok\n")
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is True and "ok" in log


def test_install_huge_output_arrives_complete(qtbot, tmp_path):
    python = make_script(tmp_path / "python", "seq 1 100000\n")
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert ok is True
    assert log.split() == [str(i) for i in range(1, 100_001)]


def test_install_accented_output_split_across_reads_is_decoded(qtbot, tmp_path):
    # "é" is two bytes in UTF-8: send them in two separate writes.
    python = make_script(
        tmp_path / "python", "printf '\\303'; sleep 0.3; printf '\\251t\\303\\251\\n'\n"
    )
    installer = PipInstaller(python)
    ok, log = collect(qtbot, installer, lambda: installer.install(["x"]))
    assert "�" not in log
    assert log.strip() == "été"


def test_install_while_running_never_starts_a_second_process(qtbot, tmp_path):
    calls = tmp_path / "calls.txt"
    python = make_script(tmp_path / "python", f'echo "$@" >> "{calls}"\nsleep 0.3\n')
    installer = PipInstaller(python)
    done = []
    installer.finished.connect(done.append)
    with qtbot.waitSignal(installer.finished, timeout=WAIT_MS):
        installer.install(["a"])
        installer.install(["b"])
        installer.install(["c"], upgrade=True)
    assert done == [True]
    assert calls.read_text().split() == ["-m", "pip", "install", "a"]


def test_cancel_when_idle_emits_nothing(qtbot, tmp_path):
    installer = PipInstaller(make_script(tmp_path / "python", "exit 0\n"))
    done = []
    installer.finished.connect(done.append)
    installer.cancel()
    installer.cancel()
    assert done == [] and not installer.is_running()


def test_cancel_twice_reports_a_single_failure(qtbot, tmp_path):
    installer = PipInstaller(make_script(tmp_path / "python", "sleep 30\n"))
    done = []
    installer.finished.connect(done.append)
    installer.install(["x"])
    qtbot.waitUntil(lambda: installer._process.state() == installer._process.ProcessState.Running)
    with qtbot.waitSignal(installer.finished, timeout=WAIT_MS):
        installer.cancel()
        installer.cancel()
    assert done == [False]
    assert not installer.is_running()


def test_installer_can_run_again_after_finishing(qtbot, tmp_path):
    python = make_script(tmp_path / "python", 'echo "ARGS: $@"\n')
    installer = PipInstaller(python)
    collect(qtbot, installer, lambda: installer.install(["a"]))
    ok, log = collect(qtbot, installer, lambda: installer.install(["b"]))
    assert ok is True
    assert "install b" in log and "install a" not in log


# --- JupyterServer -----------------------------------------------------------------------


def jupyter_script(tmp_path, body, name="python"):
    return make_script(tmp_path / name, f'if [ "$1" = "-c" ]; then exit 0; fi\n{body}')


@pytest.fixture
def servers():
    made = []
    yield made
    for srv in made:
        srv.stop()


def start_server(qtbot, servers, python, folder):
    srv = JupyterServer(python)
    servers.append(srv)
    output: list[str] = []
    srv.output.connect(output.append)
    urls: list[str] = []
    srv.started.connect(urls.append)
    assert srv.start(folder) is True
    return srv, output, urls


def test_is_installed_with_an_empty_python_path():
    assert JupyterServer("").is_installed() is False


def test_start_passes_a_long_folder_as_one_argument(qtbot, servers, tmp_path):
    folder = long_dir(tmp_path)
    python = jupyter_script(
        tmp_path, 'for a in "$@"; do echo "[$a]"; done\necho http://localhost:1/ ;exec sleep 30\n'
    )
    _srv, output, urls = start_server(qtbot, servers, python, folder)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    # QProcess hands arguments over in NFD on macOS; APFS treats both forms as one name.
    logged = unicodedata.normalize("NFC", "".join(output))
    assert f"[{folder}]" in logged


def test_url_cut_across_two_reads_is_reported_whole(qtbot, servers, tmp_path):
    python = jupyter_script(
        tmp_path,
        "printf 'http://localhost:88'; sleep 0.3; printf '99/tree?token=abc\\n'; exec sleep 30\n",
    )
    _srv, _output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    assert urls == ["http://localhost:8899/tree?token=abc"]


@pytest.mark.parametrize("host", ["127.0.0.1", "[::1]", "localhost"])
def test_url_hosts_are_recognised(qtbot, servers, tmp_path, host):
    python = jupyter_script(
        tmp_path, f"echo 'Serving at http://{host}:8888/?token=t'\nexec sleep 30\n"
    )
    _srv, _output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    assert urls == [f"http://{host}:8888/?token=t"]


def test_url_reported_once_even_when_printed_again(qtbot, servers, tmp_path):
    python = jupyter_script(
        tmp_path,
        "echo http://localhost:1/a\nsleep 0.2\n"
        "echo http://localhost:1/b\necho FIN\nexec sleep 30\n",
    )
    _srv, output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: "FIN" in "".join(output), timeout=WAIT_MS)
    assert urls == ["http://localhost:1/a"]


def test_huge_log_without_url_starts_nothing_and_is_relayed(qtbot, servers, tmp_path):
    python = jupyter_script(tmp_path, "seq 1 100000\necho FIN\nexec sleep 30\n")
    _srv, output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: "FIN" in "".join(output), timeout=WAIT_MS)
    assert urls == []
    assert "".join(output).split()[-2:] == ["100000", "FIN"]


def test_accented_log_split_across_reads_is_decoded(qtbot, servers, tmp_path):
    python = jupyter_script(
        tmp_path, "printf '\\303'; sleep 0.3; printf '\\251t\\303\\251\\nFIN\\n'; exec sleep 30\n"
    )
    _srv, output, _urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: "FIN" in "".join(output), timeout=WAIT_MS)
    assert "".join(output).split() == ["été", "FIN"]


def test_server_can_start_again_after_stopping(qtbot, servers, tmp_path):
    python = jupyter_script(tmp_path, "echo http://localhost:1/x\nexec sleep 30\n")
    srv, _output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    with qtbot.waitSignal(srv.stopped, timeout=WAIT_MS):
        srv.stop()
    assert srv.start(tmp_path) is True
    qtbot.waitUntil(lambda: len(urls) == 2, timeout=WAIT_MS)
    assert srv.is_running()


def test_stop_twice_emits_stopped_once(qtbot, servers, tmp_path):
    python = jupyter_script(tmp_path, "echo http://localhost:1/x\nexec sleep 30\n")
    srv, _output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    stopped = []
    srv.stopped.connect(lambda: stopped.append(1))
    with qtbot.waitSignal(srv.stopped, timeout=WAIT_MS):
        srv.stop()
        srv.stop()
    srv.stop()
    assert stopped == [1]
    assert not srv.is_running()


def test_remote_url_in_the_log_is_never_reported(qtbot, servers, tmp_path):
    python = jupyter_script(
        tmp_path, "echo 'Docs: https://jupyter.org/x'\necho http://localhost:1/x\nexec sleep 30\n"
    )
    _srv, _output, urls = start_server(qtbot, servers, python, tmp_path)
    qtbot.waitUntil(lambda: len(urls) == 1, timeout=WAIT_MS)
    assert urls == ["http://localhost:1/x"]
