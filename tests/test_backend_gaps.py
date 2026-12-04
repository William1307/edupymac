"""Runner behaviour that mutation testing found unpinned (see the round-2 hardening PR)."""

import os
import signal

import pytest
from test_backend_debug_client import WAIT_MS, pause_after
from test_backend_debug_client import script as client_script
from test_backend_debug_runner import ADD, debug, script, step
from test_backend_runner import Harness, text_of


@pytest.fixture
def runner(tmp_path):
    h = Harness(tmp_path)
    yield h
    h.close()


def test_running_a_file_drops_an_unfinished_console_block(runner, tmp_path):
    assert runner.run_cmd({"cmd": "exec", "code": "if True:"})[-1]["ev"] == "more"
    path = script(tmp_path, "x = 1\n")
    assert runner.run_cmd({"cmd": "run", "path": path})[-1]["ok"] is True
    events = runner.run_cmd({"cmd": "exec", "code": "print(x + 1)"})
    assert text_of(events) == "2\n" and events[-1]["ok"] is True


def test_debugging_a_file_drops_an_unfinished_console_block(runner, tmp_path):
    assert runner.run_cmd({"cmd": "exec", "code": "for i in range(3):"})[-1]["ev"] == "more"
    path = script(tmp_path, "x = 1\n")
    assert debug(runner, path)[-1]["ok"] is True
    events = runner.run_cmd({"cmd": "exec", "code": "print(x + 1)"})
    assert text_of(events) == "2\n" and events[-1]["ok"] is True


def test_sys_argv_is_the_program_path(runner, tmp_path):
    path = script(tmp_path, "import sys\nprint(sys.argv)\n")
    events = runner.run_cmd({"cmd": "run", "path": path})
    assert text_of(events) == f"{[path]}\n"


def test_console_code_run_while_paused_is_not_debugged(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5, 2])  # paused on the call; a breakpoint waits inside add()
    runner.send({"cmd": "exec", "code": "print(add(10, 20))"})
    events = runner.until("paused")
    assert text_of(events) == "30\n"
    assert events[-1]["line"] == 5  # still the same pause, not one inside add()


def test_breakpoints_still_work_after_console_code_while_paused(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5, 2])
    runner.send({"cmd": "exec", "code": "0"})
    runner.until("paused")
    paused = step(runner, "continue")[-1]
    assert (paused["ev"], paused["line"]) == ("paused", 2)


def test_code_run_with_exec_by_the_program_is_stepped_over(runner, tmp_path):
    path = script(tmp_path, 'exec("a = 1\\nb = 2")\nc = 3\n')
    debug(runner, path, [1])
    paused = step(runner, "into")[-1]
    assert (paused["file"], paused["line"]) == (path, 2)


def test_ctrl_c_while_paused_ends_the_run_quietly(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5])
    runner.proc.send_signal(signal.SIGINT)
    events = runner.until("done")
    assert events[-1]["ok"] is False
    assert "KeyboardInterrupt" not in text_of(events)


# --- StudentBdb ---------------------------------------------------------------------------


def run_to(runner, path, line):
    runner.send({"cmd": "run_to", "path": path, "line": line})
    return runner.until("paused", "done")


FIVE = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"


def test_step_out_at_module_level_after_a_step_runs_to_the_next_breakpoint(runner, tmp_path):
    path = script(tmp_path, FIVE)
    debug(runner, path, [1, 5])
    step(runner, "into")  # now stepping: line 2
    assert step(runner, "out")[-1]["line"] == 5


def test_run_to_after_a_step_goes_straight_to_the_line(runner, tmp_path):
    path = script(tmp_path, FIVE)
    debug(runner, path, [1])
    step(runner, "into")
    assert run_to(runner, path, 4)[-1]["line"] == 4


def test_run_to_inside_a_loop_stops_only_once(runner, tmp_path):
    path = script(tmp_path, "for i in range(3):\n    x = i\nprint('fin')\n")
    debug(runner, path, [1])
    assert run_to(runner, path, 2)[-1]["line"] == 2
    assert step(runner, "continue")[-1]["ev"] == "done"


def test_step_out_through_library_code_stops_back_in_the_program(runner, tmp_path):
    path = script(
        tmp_path,
        """
        import textwrap
        def garder(ligne):
            return True
        r = textwrap.indent("a\\n", "> ", garder)
        print(r)
        """,
    )
    assert debug(runner, path, [3])[-1]["line"] == 3  # inside garder, called by textwrap
    paused = step(runner, "out")[-1]
    assert (paused["ev"], paused["file"], paused["line"]) == ("paused", path, 5)


def test_breakpoints_of_the_previous_debug_run_are_forgotten(runner, tmp_path):
    path = script(tmp_path, FIVE)
    debug(runner, path, [2])
    step(runner, "continue")
    runner.send({"cmd": "debug", "path": path, "breakpoints": {}})
    assert runner.until("paused", "done")[-1]["ev"] == "done"


def test_breakpoint_in_a_file_edited_since_the_last_run_hits(runner, tmp_path):
    path = script(tmp_path, "a = 1\n")
    debug(runner, path, [1])
    step(runner, "continue")
    script(tmp_path, FIVE)  # longer now: line 5 did not exist before
    assert debug(runner, path, [5])[-1]["line"] == 5


def test_console_after_a_debug_run_is_no_longer_debugged(runner, tmp_path):
    path = script(tmp_path, "def add(a, b):\n    t = a + b\n    return t\n")
    assert debug(runner, path, [2])[-1]["ev"] == "done"  # add() is never called
    events = runner.run_cmd({"cmd": "exec", "code": "print(add(1, 2))"})
    assert [e["ev"] for e in events if e["ev"] == "paused"] == []
    assert text_of(events) == "3\n"


# --- PythonClient -------------------------------------------------------------------------


@pytest.fixture
def client(qtbot):
    from edupymac.backend.client import PythonClient

    c = PythonClient()
    with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"):
        c.start()
    yield c
    c.shutdown()


def test_unfinished_console_block_while_paused_stays_paused(qtbot, client, tmp_path):
    path = client_script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    with qtbot.waitSignal(client.needs_more, timeout=WAIT_MS):
        client.run_code("if True:")
    assert client.state == "paused"


def test_runner_dying_while_paused_ends_the_run(qtbot, client, tmp_path):
    path = client_script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS) as blocker:
        os.kill(client._process.processId(), signal.SIGKILL)
    assert blocker.args == [False]
    assert client.state == "error"


def test_student_python_is_the_one_bundled_in_the_app(tmp_path):
    from edupymac.backend import student_python

    contents = tmp_path / "EduPython.app" / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    executable = contents / "MacOS" / "edupymac"
    executable.touch()
    bundled = contents / "Resources" / "student-python" / "bin" / "python3"
    bundled.parent.mkdir(parents=True)
    bundled.touch()
    assert student_python(str(executable)) == str(bundled.resolve())
    bundled.unlink()
    assert student_python(str(executable)) == str(executable)


# --- second pass -------------------------------------------------------------------------


def test_breakpoints_sent_mid_run_are_checked_against_the_saved_file(runner, tmp_path):
    path = script(tmp_path, FIVE)
    debug(runner, path, [1])
    script(tmp_path, "a = 1\nb = 2\n")  # the student shortened and saved the file
    runner.send({"cmd": "set_breakpoints", "path": path, "lines": [5]})
    assert step(runner, "continue")[-1]["ev"] == "done"  # line 5 no longer exists


def test_ctrl_c_at_an_exception_pause_reports_nothing(runner, tmp_path):
    path = script(tmp_path, "x = 1\n1 / 0\n")
    assert debug(runner, path)[-1]["exception"]["type"] == "ZeroDivisionError"
    runner.proc.send_signal(signal.SIGINT)
    events = runner.until("done")
    assert events[-1]["ok"] is False
    assert [e for e in events if e["ev"] == "exception"] == []
    assert "ZeroDivisionError" not in text_of(events)


def test_console_code_at_an_exception_pause_leaves_tracing_off(runner, tmp_path):
    # The run has ended at an exception pause: console code must not switch tracing back on.
    path = script(tmp_path, "def f():\n    return 1\n1 / 0\n")
    assert debug(runner, path)[-1]["exception"]["type"] == "ZeroDivisionError"
    runner.send({"cmd": "exec", "code": "import sys\nprint(sys.gettrace())\n"})
    assert text_of(runner.until("paused")) == "None\n"
    runner.send({"cmd": "debug_quit"})
    runner.until("done")
    events = runner.run_cmd({"cmd": "exec", "code": "import sys\nprint(sys.gettrace())\n"})
    assert text_of(events) == "None\n"


def test_watches_changed_while_running_queue_no_extra_pause(runner, tmp_path):
    path = script(tmp_path, "a = 1\nb = input()\nc = 3\n")
    debug(runner, path, [1, 3])
    runner.send({"cmd": "step", "mode": "continue"})
    runner.until("input_request")  # running, between two pauses
    runner.send({"cmd": "set_watches", "expressions": ["a"]})
    runner.send({"cmd": "input_reply", "value": "ok"})
    assert runner.until("paused")[-1]["line"] == 3
    runner.send({"cmd": "exec", "code": "print('marqueur')"})
    events = runner.until("paused")  # a stale refresh would come first, before the output
    assert text_of(events) == "marqueur\n"
