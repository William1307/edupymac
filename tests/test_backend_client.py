"""PythonClient tests: real runner subprocesses, waited on with qtbot signals."""

import textwrap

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


def test_backend_folder_is_not_on_sys_path_before_first_run(qtbot, client):
    rec = collect(client)
    finished_ok(qtbot, client, lambda: client.run_code("import sys; print(sys.path[0])"))
    assert "backend" not in stdout_text(rec)
    finished_ok(qtbot, client, lambda: client.run_code("import protocol"))
    assert rec["exc"][-1]["type"] == "ModuleNotFoundError"


def write_script(tmp_path, body, name="script.py"):
    path = tmp_path / name
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return str(path)


def collect(client):
    """Record every signal of the client in a dict of lists."""
    rec = {"output": [], "input": [], "more": 0, "exc": [], "vars": [], "states": []}
    client.output.connect(lambda text, stream: rec["output"].append((stream, text)))
    client.input_requested.connect(rec["input"].append)
    client.needs_more.connect(lambda: rec.__setitem__("more", rec["more"] + 1))
    client.exception_raised.connect(rec["exc"].append)
    client.variables_changed.connect(rec["vars"].append)
    client.state_changed.connect(rec["states"].append)
    return rec


def finished_ok(qtbot, client, action):
    """Run ``action`` and return the ``ok`` flag of the next ``finished`` signal."""
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS) as blocker:
        action()
    return blocker.args[0]


def stdout_text(rec):
    return "".join(t for s, t in rec["output"] if s == "stdout")


def test_state_goes_inactive_ready_busy_ready(qtbot, tmp_path):
    c = PythonClient()
    assert c.state == "inactive"
    rec = collect(c)
    try:
        with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS):
            c.start()
        assert c.state == "ready"
        assert not c.is_busy()
        path = write_script(tmp_path, "x = 1\n")
        assert finished_ok(qtbot, c, lambda: c.run_file(path)) is True
        assert rec["states"] == ["ready", "busy", "ready"]
        assert c.state == "ready"
    finally:
        c.shutdown()
    assert c.state == "inactive"


def test_is_busy_while_running(qtbot, client, tmp_path):
    path = write_script(tmp_path, "input()\n")
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS):
        client.run_file(path)
    assert client.is_busy()
    assert client.state == "busy"
    assert finished_ok(qtbot, client, lambda: client.send_input("")) is True


def test_run_file_output_in_order_and_cwd(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(
        tmp_path,
        """
        import os, sys
        print("un")
        print("deux", file=sys.stderr)
        print("trois", os.path.realpath(os.getcwd()))
        """,
    )
    assert finished_ok(qtbot, client, lambda: client.run_file(path)) is True
    # Merge consecutive chunks of the same stream: print() writes its pieces separately.
    merged: list[tuple[str, str]] = []
    for stream, text in rec["output"]:
        if merged and merged[-1][0] == stream:
            merged[-1] = (stream, merged[-1][1] + text)
        else:
            merged.append((stream, text))
    assert merged == [
        ("stdout", "un\n"),
        ("stderr", "deux\n"),
        ("stdout", f"trois {tmp_path.resolve()}\n"),
    ]


def test_non_ascii_output_survives(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "print('é ê ç')\n")
    finished_ok(qtbot, client, lambda: client.run_file(path))
    assert "é ê ç" in stdout_text(rec)


def test_run_code_sees_variables_of_last_run(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "x = 41\n")
    finished_ok(qtbot, client, lambda: client.run_file(path))
    finished_ok(qtbot, client, lambda: client.run_code("x + 1"))
    assert stdout_text(rec).strip() == "42"


def test_incomplete_line_gives_needs_more_and_following_lines_complete(qtbot, client):
    rec = collect(client)
    with qtbot.waitSignal(client.needs_more, timeout=WAIT_MS):
        client.run_code("for i in range(3):")
    assert client.state == "ready"  # waiting for the next console line, not busy
    with qtbot.waitSignal(client.needs_more, timeout=WAIT_MS):
        client.run_code("    print(i)")
    assert finished_ok(qtbot, client, lambda: client.run_code("")) is True
    assert stdout_text(rec).split() == ["0", "1", "2"]
    assert rec["more"] == 2


def test_input_request_and_reply(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "n = input('Nombre ? ')\nprint('got', n)\n")
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS) as blocker:
        client.run_file(path)
    assert blocker.args == ["Nombre ? "]
    assert finished_ok(qtbot, client, lambda: client.send_input("42")) is True
    assert "got 42" in stdout_text(rec)


def test_cancelled_input_ends_run_cleanly(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "input('?')\nprint('not reached')\n")
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS):
        client.run_file(path)
    assert finished_ok(qtbot, client, lambda: client.send_input(None)) is False
    assert "not reached" not in stdout_text(rec)
    assert client.state == "ready"


def test_exception_has_user_frames_then_finished_false(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(
        tmp_path,
        """
        def boom():
            raise ValueError("oups")

        boom()
        """,
    )
    assert finished_ok(qtbot, client, lambda: client.run_file(path)) is False
    assert len(rec["exc"]) == 1
    exc = rec["exc"][0]
    assert exc["type"] == "ValueError"
    assert [f["function"] for f in exc["frames"]] == ["<module>", "boom"]
    assert "runner.py" not in exc["text"]


def test_variables_changed_lists_user_globals(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "import os\nnom = 'Zoé'\nn = 3\n")
    finished_ok(qtbot, client, lambda: client.run_file(path))
    items = {i["name"]: i for i in rec["vars"][-1]}
    assert set(items) == {"nom", "n"}
    assert items["n"] == {"name": "n", "type": "int", "repr": "3"}


def test_run_while_busy_is_ignored(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "input()\nprint('first')\n")
    with qtbot.waitSignal(client.input_requested, timeout=WAIT_MS):
        client.run_file(path)
    client.run_code("print('second')")
    client.run_file(path)
    assert finished_ok(qtbot, client, lambda: client.send_input("")) is True
    assert stdout_text(rec).split() == ["first"]


def test_stop_interrupts_infinite_loop(qtbot, client, tmp_path):
    rec = collect(client)
    path = write_script(tmp_path, "print('go', flush=True)\nwhile True:\n    pass\n")
    with qtbot.waitSignal(client.output, timeout=WAIT_MS):
        client.run_file(path)
    with qtbot.waitSignal(client.finished, timeout=3000) as blocker:
        client.stop()
    assert blocker.args == [False]
    assert "KeyboardInterrupt" in "".join(t for _, t in rec["output"])
    assert client.state == "ready"


def test_stop_kills_and_restarts_a_process_that_ignores_sigint(qtbot, client, tmp_path):
    path = write_script(
        tmp_path,
        """
        import signal
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        print("go", flush=True)
        while True:
            pass
        """,
    )
    with qtbot.waitSignal(client.output, timeout=WAIT_MS):
        client.run_file(path)
    with qtbot.waitSignal(client.restarted, timeout=5000):
        client.stop()
    qtbot.waitUntil(lambda: client.state == "ready", timeout=WAIT_MS)
    # the fresh process works
    rec = collect(client)
    finished_ok(qtbot, client, lambda: client.run_code("print(1 + 1)"))
    assert stdout_text(rec).strip() == "2"


def test_stop_when_idle_does_nothing(qtbot, client):
    client.stop()
    assert client.state == "ready"


def test_crashed_process_gives_error_and_restart_recovers(qtbot, client):
    with qtbot.waitSignal(
        client.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "error"
    ):
        client.run_code("import os; os._exit(3)")
    assert client.state == "error"
    assert not client.is_busy()
    with qtbot.waitSignal(
        client.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"
    ):
        client.restart()
    rec = collect(client)
    finished_ok(qtbot, client, lambda: client.run_code("print('back')"))
    assert stdout_text(rec).strip() == "back"


def test_crash_while_busy_reports_finished_false(qtbot, client):
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS) as blocker:
        client.run_code("import os; os._exit(1)")
    assert blocker.args == [False]


def test_restart_gives_a_fresh_namespace(qtbot, client):
    finished_ok(qtbot, client, lambda: client.run_code("secret = 1"))
    with qtbot.waitSignal(
        client.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"
    ):
        client.restart()
    rec = collect(client)
    finished_ok(qtbot, client, lambda: client.run_code("print('secret' in globals())"))
    assert stdout_text(rec).strip() == "False"


def test_output_written_directly_to_the_process_streams_is_forwarded(qtbot, client):
    rec = collect(client)
    code = "import os; os.write(1, b'direct out\\n'); os.write(2, b'direct err\\n')"
    finished_ok(qtbot, client, lambda: client.run_code(code))
    qtbot.waitUntil(lambda: ("stderr", "direct err\n") in rec["output"], timeout=WAIT_MS)
    assert ("stdout", "direct out\n") in rec["output"]


def test_shutdown_ends_the_process(qtbot):
    c = PythonClient()
    with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS):
        c.start()
    c.shutdown()
    assert c.state == "inactive"
    c.shutdown()  # idempotent
