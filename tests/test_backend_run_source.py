"""Running the editor's text without saving: ``run_file(name, source)`` and ``debug_file``."""

import os

import pytest

from edupymac.backend.client import PythonClient

WAIT_MS = 10_000


@pytest.fixture
def client(qtbot):
    c = PythonClient()
    with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"):
        c.start()
    yield c
    c.shutdown()


def _run(qtbot, client, action):
    out, errors = [], []
    client.output.connect(lambda text, _stream: out.append(text))
    client.exception_raised.connect(errors.append)
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS):
        action()
    return "".join(out), errors


def test_saved_file_runs_the_given_text_as_a_script(qtbot, client, tmp_path):
    (tmp_path / "voisin.py").write_text("VALEUR = 7\n", encoding="utf-8")
    path = tmp_path / "prog.py"
    path.write_text("print('disque')\n", encoding="utf-8")
    source = (
        "import os, voisin\n"
        "print('tampon', __name__, __file__, os.path.realpath(os.getcwd()), voisin.VALEUR)\n"
    )
    out, _ = _run(qtbot, client, lambda: client.run_file(str(path), source))
    assert out == f"tampon __main__ {path} {tmp_path.resolve()} 7\n"


def test_traceback_shows_the_given_text_not_the_file(qtbot, client, tmp_path):
    path = tmp_path / "prog.py"
    path.write_text("a = 1\nb = 2\n", encoding="utf-8")
    _, errors = _run(qtbot, client, lambda: client.run_file(str(path), "x = 1\n1 / 0\n"))
    assert f'File "{path}", line 2' in errors[0]["text"]
    assert "1 / 0" in errors[0]["text"]


def test_untitled_text_runs_from_home_and_names_its_tab(qtbot, client):
    out, errors = _run(
        qtbot,
        client,
        lambda: client.run_file("<module1>", "import os\nprint(os.getcwd())\nboum\n"),
    )
    assert out == os.path.expanduser("~") + "\n"
    assert 'File "<module1>", line 3' in errors[0]["text"]
    assert "boum" in errors[0]["text"]


def test_untitled_text_pauses_on_its_breakpoints(qtbot, client):
    with qtbot.waitSignal(client.paused, timeout=WAIT_MS) as blocker:
        client.debug_file("<module1>", {"<module1>": {2}}, "a = 1\nb = 2\n")
    assert (blocker.args[0]["file"], blocker.args[0]["line"]) == ("<module1>", 2)
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS):
        client.resume()
