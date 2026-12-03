"""PythonClient debug methods: real runner subprocesses, waited on with qtbot signals."""

import textwrap

import pytest

from edupymac.backend.client import PythonClient

WAIT_MS = 10_000

ADD = """
def add(a, b):
    total = a + b
    return total
x = 1
y = add(x, 2)
print(y)
"""


@pytest.fixture
def client(qtbot):
    c = PythonClient()
    with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"):
        c.start()
    yield c
    c.shutdown()


def script(tmp_path, body=ADD):
    path = tmp_path / "prog.py"
    path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return str(path)


def pause_after(qtbot, client, action):
    with qtbot.waitSignal(client.paused, timeout=WAIT_MS) as blocker:
        action()
    return blocker.args[0]


def finish_after(qtbot, client, action):
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS) as blocker:
        action()
    return blocker.args[0]


def test_debug_file_pauses_with_state_paused(qtbot, client, tmp_path):
    path = script(tmp_path)
    states = []
    client.state_changed.connect(states.append)
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    assert (event["file"], event["line"]) == (path, 5)
    assert client.state == "paused"
    assert not client.is_busy()
    assert states == ["busy", "paused"]


def test_debug_file_ignored_unless_ready(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    client.debug_file(path, {path: {1}})  # paused: ignored
    assert client.state == "paused"


def test_steps_make_the_client_busy_then_paused(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    event = pause_after(qtbot, client, client.step_into)
    assert event["line"] == 2
    event = pause_after(qtbot, client, client.step_out)
    assert event["line"] == 6
    assert finish_after(qtbot, client, client.resume) is True
    assert client.state == "ready"


def test_run_to_and_resume_to_next_breakpoint(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    assert pause_after(qtbot, client, lambda: client.run_to(path, 6))["line"] == 6


def test_step_over_then_resume_to_next_breakpoint(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {2, 6}}))
    assert pause_after(qtbot, client, client.step_over)["line"] == 3
    assert pause_after(qtbot, client, client.resume)["line"] == 6


def test_step_methods_ignored_unless_paused(qtbot, client):
    client.step_into()
    client.resume()
    client.run_to("/nowhere.py", 1)
    assert client.state == "ready"


def test_set_breakpoints_while_running(qtbot, client, tmp_path):
    path = script(tmp_path, "input()\na = 1\nb = 2\n")
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS):
        client.debug_file(path, {})
    client.set_breakpoints(path, {3})
    event = pause_after(qtbot, client, lambda: client.send_input(""))
    assert event["line"] == 3


def test_watches_are_remembered_and_sent_with_the_next_debug(qtbot, client, tmp_path):
    path = script(tmp_path, "k = 3\nk = 4\n")
    client.set_watches(["2*k"])
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: {2}}))
    assert event["watches"] == [{"expr": "2*k", "repr": "6"}]
    # set while paused: a fresh ``paused`` comes back
    event = pause_after(qtbot, client, lambda: client.set_watches(["k+1"]))
    assert event["watches"] == [{"expr": "k+1", "repr": "4"}]
    assert client.state == "paused"


def test_run_code_while_paused_stays_paused(qtbot, client, tmp_path):
    path = script(tmp_path, "def f():\n    k = 1\n    return k\nf()\n")
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {3}}))
    out = []
    client.output.connect(lambda text, stream: out.append(text))
    event = pause_after(qtbot, client, lambda: client.run_code("k = 41 + 1; print(k)"))
    assert {"name": "k", "type": "int", "repr": "42"} in event["locals"]
    assert "".join(out) == "42\n"
    assert client.state == "paused"


def test_stop_while_paused_ends_with_finished_false_and_no_traceback(qtbot, client, tmp_path):
    path = script(tmp_path)
    exceptions = []
    client.exception_raised.connect(exceptions.append)
    restarts = []
    client.restarted.connect(lambda: restarts.append(1))
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    assert finish_after(qtbot, client, client.stop) is False
    assert exceptions == [] and restarts == []
    assert client.state == "ready"


def test_uncaught_error_pauses_then_a_step_ends_the_run(qtbot, client, tmp_path):
    path = script(tmp_path, "x = 1\nprint(1 / 0)\n")
    exceptions = []
    client.exception_raised.connect(exceptions.append)
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {}))
    assert event["exception"]["type"] == "ZeroDivisionError"
    assert finish_after(qtbot, client, client.step_over) is False
    assert exceptions[-1]["type"] == "ZeroDivisionError"


def test_stop_while_busy_in_a_debug_run_interrupts(qtbot, client, tmp_path):
    path = script(tmp_path, "print('in loop')\nwhile True:\n    pass\n")
    out = []
    client.output.connect(lambda text, _stream: out.append(text))
    client.debug_file(path, {})
    # Wait until the loop runs: an earlier SIGINT would be lost and the kill fallback used.
    qtbot.waitUntil(lambda: "in loop" in "".join(out), timeout=WAIT_MS)
    assert client.is_busy()
    assert finish_after(qtbot, client, client.stop) is False
    assert client.state == "ready"


def test_input_during_a_debug_run(qtbot, client, tmp_path):
    path = script(tmp_path, "name = input('? ')\nprint(name)\n")
    out = []
    client.output.connect(lambda text, stream: out.append(text))
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS):
        client.debug_file(path, {})
    assert finish_after(qtbot, client, lambda: client.send_input("Zoé")) is True
    assert "Zoé" in "".join(out)
