"""Debugger tests at the protocol level: a real runner subprocess, no Qt."""

import textwrap

import pytest
from test_backend_runner import Harness, text_of

ADD = """
def add(a, b):
    total = a + b
    return total
x = 1
y = add(x, 2)
print(y)
"""
# ``textwrap.dedent`` + a leading newline: line 1 is ``def add``, so the call is line 5.


@pytest.fixture
def runner(tmp_path):
    h = Harness(tmp_path)
    yield h
    h.close()


def script(tmp_path, body, name="prog.py"):
    path = tmp_path / name
    path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return str(path)


def debug(runner, path, lines=(), watches=None):
    """Start a debug run and return the events up to the first pause (or the end)."""
    if watches is not None:
        runner.send({"cmd": "set_watches", "expressions": watches})
    runner.send({"cmd": "debug", "path": path, "breakpoints": {path: list(lines)}})
    return runner.until("paused", "done")


def step(runner, mode):
    runner.send({"cmd": "step", "mode": mode})
    return runner.until("paused", "done")


def names(items):
    return {i["name"]: i["repr"] for i in items}


def test_breakpoint_pauses_with_frames_and_bounded_variables(runner, tmp_path):
    path = script(tmp_path, ADD)
    paused = debug(runner, path, [5])[-1]
    assert paused["ev"] == "paused"
    assert (paused["file"], paused["line"]) == (path, 5)
    assert paused["frames"] == [{"file": path, "line": 5, "function": "<module>"}]
    assert names(paused["globals"])["x"] == "1"
    assert {"name", "type", "repr"} == set(paused["globals"][0])
    assert paused["exception"] is None
    assert paused["watches"] == []


def test_step_into_enters_student_function(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5])
    paused = step(runner, "into")[-1]
    assert paused["line"] == 2
    assert [f["function"] for f in paused["frames"]] == ["<module>", "add"]
    assert paused["frames"][0]["line"] == 5  # outermost first, at the call
    assert names(paused["locals"]) == {"a": "1", "b": "2"}


def test_step_over_runs_the_call(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5])
    paused = step(runner, "over")[-1]
    assert (paused["line"], paused["frames"][-1]["function"]) == (6, "<module>")
    assert names(paused["globals"])["y"] == "3"


def test_step_out_returns_to_the_caller(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [2])
    paused = step(runner, "out")[-1]
    assert paused["frames"][-1]["function"] == "<module>"
    assert paused["line"] == 6


def test_resume_runs_to_next_breakpoint_then_to_the_end(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [2, 6])
    assert step(runner, "continue")[-1]["line"] == 6
    events = step(runner, "continue")
    assert events[-1] == {"ev": "done", "ok": True}
    assert text_of(events) == "3\n"
    assert any(e["ev"] == "variables" for e in events)


def test_step_into_never_enters_the_stdlib(runner, tmp_path):
    path = script(
        tmp_path,
        """
        import random
        n = random.randint(1, 1)
        print(n)
        """,
    )
    debug(runner, path, [2])
    paused = step(runner, "into")[-1]
    assert (paused["line"], paused["file"]) == (3, path)
    assert len(paused["frames"]) == 1


def test_step_into_stdlib_callback_stops_in_student_code(runner, tmp_path):
    path = script(
        tmp_path,
        """
        def key(v):
            return -v
        print(sorted([1, 2], key=key))
        """,
    )
    debug(runner, path, [3])
    paused = step(runner, "into")[-1]
    assert paused["frames"][-1]["function"] == "key"
    assert [f["function"] for f in paused["frames"]] == ["<module>", "key"]


def test_run_to_stops_at_the_line(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5])
    runner.send({"cmd": "run_to", "path": path, "line": 6})
    paused = runner.until("paused", "done")[-1]
    assert paused["line"] == 6


def test_set_breakpoints_while_running_takes_effect(runner, tmp_path):
    path = script(
        tmp_path,
        """
        input()
        a = 1
        b = 2
        """,
    )
    runner.send({"cmd": "debug", "path": path, "breakpoints": {}})
    assert runner.until("input_request", "paused", "done")[-1]["ev"] == "input_request"
    runner.send({"cmd": "set_breakpoints", "path": path, "lines": [3]})
    runner.send({"cmd": "input_reply", "value": ""})
    paused = runner.until("paused", "done")[-1]
    assert paused["line"] == 3


def test_watches_follow_every_pause_and_refresh_when_set_while_paused(runner, tmp_path):
    path = script(
        tmp_path,
        """
        k = 3
        k = 4
        k = 5
        """,
    )
    paused = debug(runner, path, [2, 3], watches=["2*k", "undefined"])[-1]
    assert paused["watches"] == [
        {"expr": "2*k", "repr": "6"},
        {"expr": "undefined", "repr": "<erreur: NameError>"},
    ]
    runner.send({"cmd": "set_watches", "expressions": ["k+1"]})
    fresh = runner.until("paused")[-1]
    assert fresh["watches"] == [{"expr": "k+1", "repr": "4"}]
    assert step(runner, "continue")[-1]["watches"] == [{"expr": "k+1", "repr": "5"}]


def test_uncaught_exception_pauses_on_the_error_line(runner, tmp_path):
    path = script(
        tmp_path,
        """
        x = 1
        print(1 / 0)
        """,
    )
    paused = debug(runner, path)[-1]
    assert paused["line"] == 2
    assert paused["exception"]["type"] == "ZeroDivisionError"
    assert "division" in paused["exception"]["message"]
    events = step(runner, "into")
    kinds = [e["ev"] for e in events]
    assert kinds.index("exception") < kinds.index("done")
    assert events[-1] == {"ev": "done", "ok": False}


def test_exec_while_paused_uses_the_paused_frame_and_stays_paused(runner, tmp_path):
    path = script(
        tmp_path,
        """
        def f():
            k = 1
            return k
        f()
        print("fin")
        """,
    )
    debug(runner, path, [3])
    runner.send({"cmd": "exec", "code": "k = k + 9"})
    paused = runner.until("paused", "done")[-1]
    assert paused["ev"] == "paused" and names(paused["locals"])["k"] == "10"
    runner.send({"cmd": "exec", "code": "print(k)"})
    events = runner.until("paused", "done")
    assert text_of(events) == "10\n"
    assert events[-1]["ev"] == "paused"
    # the program continues with the changed local
    assert step(runner, "continue")[-1] == {"ev": "done", "ok": True}


def test_input_works_during_a_debug_run(runner, tmp_path):
    path = script(
        tmp_path,
        """
        a = 1
        name = input("nom ? ")
        print(name)
        """,
    )
    debug(runner, path, [1])
    assert step(runner, "over")[-1]["line"] == 2
    runner.send({"cmd": "step", "mode": "over"})
    events = runner.until("input_request", "paused", "done")
    assert events[-1] == {"ev": "input_request", "prompt": "nom ? "}
    runner.send({"cmd": "input_reply", "value": "Zoé"})
    paused = runner.until("paused", "done")[-1]
    assert paused["line"] == 3 and names(paused["globals"])["name"] == "'Zoé'"


def test_debug_quit_ends_without_a_traceback(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [5])
    runner.send({"cmd": "debug_quit"})
    events = runner.until("done")
    assert events[-1] == {"ev": "done", "ok": False}
    assert not [e for e in events if e["ev"] == "exception"]
    assert text_of(events) == ""
    # the runner is still usable
    runner.send({"cmd": "exec", "code": "print('ok')"})
    assert text_of(runner.until("done")) == "ok\n"
