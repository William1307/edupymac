"""Edge cases for the debugger runner: empty input, huge reprs, long paths, concurrent calls."""

import shutil
import sys
import textwrap
import threading
from pathlib import Path

import pytest
from test_backend_debug_runner import ADD, debug, names, script, step
from test_backend_runner import Harness, text_of

from edupymac.backend import debugger as debugger_module
from edupymac.backend import runner as runner_module


@pytest.fixture
def runner(tmp_path):
    h = Harness(tmp_path)
    yield h
    h.close()


# --- where the runner lives ---------------------------------------------------------------


def test_runner_frames_stay_hidden_when_installed_under_a_symlink(tmp_path):
    """/tmp, a DMG volume or a symlinked home: the runner must still recognise its own files."""
    real = tmp_path / "real"
    real.mkdir()
    for name in ("runner.py", "debugger.py", "protocol.py"):
        shutil.copy(Path(runner_module.__file__).with_name(name), real / name)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    h = Harness(tmp_path, runner_path=str(link / "runner.py"))
    try:
        path = script(tmp_path, ADD)
        paused = debug(h, path, [5])[-1]
        assert paused["frames"] == [{"file": path, "line": 5, "function": "<module>"}]
        paused = step(h, "into")[-1]
        assert [f["function"] for f in paused["frames"]] == ["<module>", "add"]
    finally:
        h.close()


def test_error_in_debug_run_hides_the_debugger_frames(runner, tmp_path):
    path = script(tmp_path, "x = 1\nprint(1 / 0)\n")
    debug(runner, path)
    events = step(runner, "continue")
    error = next(e for e in events if e["ev"] == "exception")
    assert [f["file"] for f in error["frames"]] == [path]
    assert "debugger.py" not in error["text"]
    assert "bdb.py" not in error["text"]


# --- empty input ------------------------------------------------------------------------


def test_debug_of_an_empty_file_ends_without_pausing(runner, tmp_path):
    path = script(tmp_path, "")
    events = debug(runner, path, [1])
    assert events[-1] == {"ev": "done", "ok": True}
    assert not [e for e in events if e["ev"] == "paused"]


def test_set_breakpoints_without_lines_clears_them(runner, tmp_path):
    path = script(tmp_path, "input()\na = 1\nb = 2\n")
    runner.send({"cmd": "debug", "path": path, "breakpoints": {path: [3]}})
    assert runner.until("input_request", "paused", "done")[-1]["ev"] == "input_request"
    runner.send({"cmd": "set_breakpoints", "path": path})  # no "lines" key at all
    runner.send({"cmd": "input_reply", "value": ""})
    assert runner.until("paused", "done")[-1] == {"ev": "done", "ok": True}


def test_empty_watch_list_gives_no_watches(runner, tmp_path):
    path = script(tmp_path, "k = 1\nk = 2\n")
    paused = debug(runner, path, [2], watches=[])[-1]
    assert paused["watches"] == []


def test_empty_watch_expression_reports_an_error_not_a_crash(runner, tmp_path):
    path = script(tmp_path, "k = 1\nk = 2\n")
    paused = debug(runner, path, [2], watches=["", "   "])[-1]
    assert [w["repr"] for w in paused["watches"]] == ["<erreur: SyntaxError>"] * 2


def test_exec_of_empty_code_while_paused_stays_paused(runner, tmp_path):
    path = script(tmp_path, "k = 1\nk = 2\n")
    debug(runner, path, [2])
    runner.send({"cmd": "exec", "code": ""})
    assert runner.until("paused", "done")[-1]["ev"] == "paused"


def test_incomplete_exec_while_paused_asks_for_more_and_stays_paused(runner, tmp_path):
    path = script(tmp_path, "k = 1\nk = 2\n")
    debug(runner, path, [2])
    runner.send({"cmd": "exec", "code": "if k == 1:"})
    assert runner.until("more", "paused", "done")[-1]["ev"] == "more"
    runner.send({"cmd": "exec", "code": "    print('un')"})
    assert runner.until("more", "paused", "done")[-1]["ev"] == "more"
    runner.send({"cmd": "exec", "code": ""})
    events = runner.until("paused", "done")
    assert text_of(events) == "un\n"
    assert events[-1]["ev"] == "paused"


# --- invalid and boundary lines ---------------------------------------------------------


@pytest.mark.parametrize("line", [0, -1, 999])
def test_breakpoints_outside_the_file_are_ignored(runner, tmp_path, line):
    path = script(tmp_path, ADD)
    events = debug(runner, path, [line])
    assert events[-1] == {"ev": "done", "ok": True}


def test_breakpoint_on_the_last_line_pauses_there(runner, tmp_path):
    path = script(tmp_path, ADD)
    last = len(Path(path).read_text().splitlines())
    paused = debug(runner, path, [last])[-1]
    assert paused["line"] == last == 6


def test_breakpoint_on_line_one_pauses_before_anything_runs(runner, tmp_path):
    path = script(tmp_path, "print('a')\nprint('b')\n")
    events = debug(runner, path, [1])
    assert events[-1]["line"] == 1
    assert text_of(events) == ""


def test_run_to_a_blank_line_runs_to_the_end(runner, tmp_path):
    path = script(tmp_path, "a = 1\n\nb = 2\n")
    debug(runner, path, [1])
    runner.send({"cmd": "run_to", "path": path, "line": 2})
    assert runner.until("paused", "done")[-1] == {"ev": "done", "ok": True}


def test_step_out_at_module_level_behaves_like_resume(runner, tmp_path):
    path = script(tmp_path, ADD)
    debug(runner, path, [4, 6])
    paused = step(runner, "out")[-1]
    assert paused["line"] == 6  # the next breakpoint, as resume would (step over gives 5)


def test_debug_quit_at_an_exception_pause_reports_no_exception(runner, tmp_path):
    path = script(tmp_path, "x = 1\nprint(1 / 0)\n")
    assert debug(runner, path)[-1]["exception"]["type"] == "ZeroDivisionError"
    runner.send({"cmd": "debug_quit"})
    events = runner.until("done")
    assert events[-1] == {"ev": "done", "ok": False}
    assert not [e for e in events if e["ev"] == "exception"]


# --- huge reprs -------------------------------------------------------------------------


def test_huge_locals_and_watches_are_bounded(runner, tmp_path):
    path = script(
        tmp_path,
        """
        big = "x" * 1_000_000
        nested = [[list(range(10_000))] * 50] * 50
        stop = 1
        """,
    )
    paused = debug(runner, path, [3], watches=["big", "nested", "big * 2"])[-1]
    for item in paused["globals"]:
        assert len(item["repr"]) <= runner_module._MAX_REPR
    for watch in paused["watches"]:
        assert len(watch["repr"]) <= runner_module._MAX_REPR


def test_watch_whose_repr_raises_does_not_break_the_pause(runner, tmp_path):
    path = script(
        tmp_path,
        """
        class Bad:
            def __repr__(self):
                raise RuntimeError("non")
        b = Bad()
        stop = 1
        """,
    )
    paused = debug(runner, path, [5], watches=["b"])[-1]
    assert paused["watches"] == [{"expr": "b", "repr": runner_module._REPR_FAILED}]
    assert names(paused["globals"])["b"] == runner_module._REPR_FAILED


def test_huge_exception_message_still_pauses(runner, tmp_path):
    path = script(tmp_path, "raise ValueError('e' * 100_000)\n")
    paused = debug(runner, path)[-1]
    assert paused["exception"]["type"] == "ValueError"
    assert paused["line"] == 1


# --- long paths -------------------------------------------------------------------------


def test_breakpoints_work_in_a_long_path_with_spaces_and_accents(runner, tmp_path):
    folder = tmp_path
    for i in range(6):
        folder = folder / f"Dossier élève n°{i} avec un nom vraiment très long"
    folder.mkdir(parents=True)
    path = script(folder, ADD, name="mon programme à moi.py")
    assert len(path) > 300
    paused = debug(runner, path, [6])[-1]
    assert (paused["file"], paused["line"]) == (path, 6)
    assert step(runner, "continue")[-1] == {"ev": "done", "ok": True}


def test_breakpoints_set_through_a_symlinked_folder_still_hit(runner, tmp_path):
    real = tmp_path / "vrai"
    real.mkdir()
    link = tmp_path / "lien"
    link.symlink_to(real, target_is_directory=True)
    script(real, ADD)
    via_link = str(link / "prog.py")
    paused = debug(runner, via_link, [5])[-1]
    assert paused["line"] == 5


# --- concurrent calls -------------------------------------------------------------------


def test_breakpoint_changes_racing_a_running_loop_never_break_it(tmp_path):
    """The reader thread edits breakpoints while the main thread traces. A guard: bdb reads
    ``self.breaks`` without our lock, but no failure could be provoked on CPython 3.13."""
    path = str(tmp_path / "loop.py")
    Path(path).write_text(
        textwrap.dedent(
            """
            total = 0
            for i in range(60_000):
                total += i
            if total < 0:
                never = 1
            """
        ).lstrip("\n"),
        encoding="utf-8",
    )
    code = compile(Path(path).read_text(), path, "exec")
    bdb = debugger_module.StudentBdb(lambda f: f == path, lambda frame: {"cmd": "step"})
    stop = threading.Event()

    def hammer():
        while not stop.is_set():
            bdb.set_file_breakpoints(path, [5])
            bdb.set_file_breakpoints(path, [])

    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    thread = threading.Thread(target=hammer)
    thread.start()
    try:
        namespace = {"__name__": "__main__"}
        bdb.run_student(code, namespace, {path: [5]})
    finally:
        stop.set()
        thread.join()
        sys.setswitchinterval(old)
        bdb.clear_all_breaks()
    assert namespace["total"] == sum(range(60_000))


def test_many_watch_updates_while_running_keep_only_the_last(runner, tmp_path):
    path = script(tmp_path, "input()\nk = 7\nk = 8\n")
    runner.send({"cmd": "debug", "path": path, "breakpoints": {path: [3]}})
    assert runner.until("input_request", "paused", "done")[-1]["ev"] == "input_request"
    for i in range(200):
        runner.send({"cmd": "set_watches", "expressions": [f"k + {i}"]})
    runner.send({"cmd": "input_reply", "value": ""})
    paused = runner.until("paused", "done")[-1]
    assert paused["watches"] == [{"expr": "k + 199", "repr": "206"}]


def test_many_breakpoint_updates_while_paused_apply_the_last(runner, tmp_path):
    path = script(tmp_path, "a = 1\nb = 2\nc = 3\nd = 4\n")
    debug(runner, path, [1])
    for i in range(100):
        runner.send({"cmd": "set_breakpoints", "path": path, "lines": [2 + i % 2]})
    runner.send({"cmd": "set_breakpoints", "path": path, "lines": [4]})
    assert step(runner, "continue")[-1]["line"] == 4
