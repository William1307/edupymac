"""Runner tests: a real runner subprocess driven over a plain Unix socket (no Qt)."""

import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import time

import pytest

from edupymac.backend import runner as runner_module
from edupymac.backend.protocol import decode_lines, encode


class Harness:
    """Speaks the IDE side of the protocol to a runner subprocess."""

    def __init__(self, tmp_path, runner_path=None):
        # AF_UNIX paths are limited to ~104 bytes on macOS: pytest's tmp_path is too long.
        self.sock_dir = tempfile.mkdtemp(prefix="ep", dir="/tmp")
        self.sock_path = os.path.join(self.sock_dir, "r.sock")
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(self.sock_path)
        server.listen(1)
        self.proc = subprocess.Popen(
            [sys.executable, "-u", "-P", runner_path or runner_module.__file__, self.sock_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        server.settimeout(10)
        self.conn, _ = server.accept()
        server.close()
        self.conn.settimeout(10)
        self.buffer = b""
        self.pending: list[dict] = []
        self.events = [self.next_event()]

    def send(self, msg):
        self.conn.sendall(encode(msg))

    def next_event(self):
        while not self.pending:
            chunk = self.conn.recv(65536)
            assert chunk, "runner closed the connection"
            msgs, self.buffer = decode_lines(self.buffer + chunk)
            self.pending.extend(msgs)
        return self.pending.pop(0)

    def until(self, *names):
        """Collect events up to and including the first one whose ``ev`` is in names."""
        got = []
        while True:
            ev = self.next_event()
            got.append(ev)
            if ev["ev"] in names:
                return got

    def run_cmd(self, msg):
        self.send(msg)
        return self.until("done", "more")

    def close(self):
        self.conn.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        if self.proc.stderr:
            self.proc.stderr.close()
        shutil.rmtree(self.sock_dir, ignore_errors=True)


@pytest.fixture
def runner(tmp_path):
    h = Harness(tmp_path)
    yield h
    h.close()


def write_script(tmp_path, body, name="script.py"):
    path = tmp_path / name
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return str(path)


def text_of(events, stream=None):
    return "".join(
        e["text"] for e in events if e["ev"] == "output" and stream in (None, e["stream"])
    )


def test_runner_says_ready_first_with_its_version(runner):
    # The runner is started with this test's interpreter.
    assert runner.events == [{"ev": "ready", "version": sys.version, "platform": sys.platform}]


def test_run_outputs_in_order_with_both_streams(runner, tmp_path):
    path = write_script(
        tmp_path,
        """
        import sys
        print("un")
        print("deux", file=sys.stderr)
        print("trois")
        """,
    )
    events = runner.run_cmd({"cmd": "run", "path": path})
    outputs = [(e["stream"], e["text"]) for e in events if e["ev"] == "output"]
    assert outputs == [
        ("stdout", "un"),
        ("stdout", "\n"),
        ("stderr", "deux"),
        ("stderr", "\n"),
        ("stdout", "trois"),
        ("stdout", "\n"),
    ]
    assert events[-1] == {"ev": "done", "ok": True}


def test_run_sets_cwd_file_and_main_name(runner, tmp_path):
    path = write_script(
        tmp_path,
        """
        import os, sys
        print(__name__, __file__, os.getcwd(), sys.path[0])
        """,
    )
    events = runner.run_cmd({"cmd": "run", "path": path})
    folder = os.path.realpath(tmp_path)
    parts = text_of(events).split()
    assert parts[0] == "__main__"
    assert parts[1] == path
    assert os.path.realpath(parts[2]) == folder
    assert os.path.realpath(parts[3]) == folder


def test_run_uses_fresh_namespace_each_time(runner, tmp_path):
    first = write_script(tmp_path, "secret = 1\n", "first.py")
    second = write_script(tmp_path, "print('secret' in globals())\n", "second.py")
    runner.run_cmd({"cmd": "run", "path": first})
    events = runner.run_cmd({"cmd": "run", "path": second})
    assert text_of(events).strip() == "False"


def test_run_can_import_sibling_module(runner, tmp_path):
    (tmp_path / "helper_mod.py").write_text("VALUE = 'é'\n", encoding="utf-8")
    path = write_script(tmp_path, "import helper_mod\nprint(helper_mod.VALUE)\n")
    events = runner.run_cmd({"cmd": "run", "path": path})
    assert text_of(events).strip() == "é"


def test_exec_sees_variables_from_last_run(runner, tmp_path):
    path = write_script(tmp_path, "x = 20\n")
    runner.run_cmd({"cmd": "run", "path": path})
    events = runner.run_cmd({"cmd": "exec", "code": "x + 1"})
    assert text_of(events).strip() == "21"
    assert events[-1] == {"ev": "done", "ok": True}


def test_exec_works_before_any_run(runner):
    events = runner.run_cmd({"cmd": "exec", "code": "y = 5"})
    assert events[-1] == {"ev": "done", "ok": True}
    events = runner.run_cmd({"cmd": "exec", "code": "print(y)"})
    assert text_of(events).strip() == "5"


def test_incomplete_line_gives_more_then_following_lines_complete_it(runner):
    events = runner.run_cmd({"cmd": "exec", "code": "for i in range(3):"})
    assert events[-1] == {"ev": "more"}
    events = runner.run_cmd({"cmd": "exec", "code": "    print(i)"})
    assert events[-1] == {"ev": "more"}
    events = runner.run_cmd({"cmd": "exec", "code": ""})
    assert text_of(events).split() == ["0", "1", "2"]
    assert events[-1] == {"ev": "done", "ok": True}


def test_exec_multiline_selection_runs_as_a_whole(runner):
    code = "a = 1\nb = a + 1\nprint(a, b)"
    events = runner.run_cmd({"cmd": "exec", "code": code})
    assert text_of(events).strip() == "1 2"
    assert events[-1] == {"ev": "done", "ok": True}


def test_input_request_and_reply(runner, tmp_path):
    path = write_script(tmp_path, "n = input('Nombre ? ')\nprint('got', n)\n")
    runner.send({"cmd": "run", "path": path})
    events = runner.until("input_request")
    assert events[-1] == {"ev": "input_request", "prompt": "Nombre ? "}
    runner.send({"cmd": "input_reply", "value": "42"})
    events = runner.until("done")
    assert text_of(events).strip() == "got 42"
    assert events[-1] == {"ev": "done", "ok": True}


def test_cancelled_input_interrupts_cleanly(runner, tmp_path):
    path = write_script(tmp_path, "input('?')\nprint('not reached')\n")
    runner.send({"cmd": "run", "path": path})
    runner.until("input_request")
    runner.send({"cmd": "input_reply", "value": None})
    events = runner.until("done")
    assert "not reached" not in text_of(events)
    assert "KeyboardInterrupt" in text_of(events)
    assert events[-1] == {"ev": "done", "ok": False}
    # the runner is still usable afterwards
    events = runner.run_cmd({"cmd": "exec", "code": "1 + 1"})
    assert text_of(events).strip() == "2"


def test_exception_reports_user_frames_only(runner, tmp_path):
    path = write_script(
        tmp_path,
        """
        def boom():
            raise ValueError("oups")

        def call():
            boom()

        call()
        """,
    )
    events = runner.run_cmd({"cmd": "run", "path": path})
    exc = next(e for e in events if e["ev"] == "exception")
    assert exc["type"] == "ValueError"
    assert exc["message"] == "oups"
    assert [(f["function"], f["line"]) for f in exc["frames"]] == [
        ("<module>", 8),
        ("call", 6),
        ("boom", 3),
    ]
    assert all(f["file"] == path for f in exc["frames"])
    assert "runner.py" not in exc["text"]
    assert exc["text"].startswith("Traceback (most recent call last):")
    assert exc["text"].rstrip().endswith("ValueError: oups")
    assert events[-1] == {"ev": "done", "ok": False}


def test_syntax_error_in_run_is_reported_with_location(runner, tmp_path):
    path = write_script(tmp_path, "x = 1\nif x\n    pass\n")
    events = runner.run_cmd({"cmd": "run", "path": path})
    exc = next(e for e in events if e["ev"] == "exception")
    assert exc["type"] == "SyntaxError"
    assert exc["frames"] == [{"file": path, "line": 2, "function": "<module>"}]
    assert "runner.py" not in exc["text"]
    assert events[-1] == {"ev": "done", "ok": False}


def test_exception_in_exec_has_no_runner_frames(runner):
    events = runner.run_cmd({"cmd": "exec", "code": "1 / 0"})
    exc = next(e for e in events if e["ev"] == "exception")
    assert exc["type"] == "ZeroDivisionError"
    assert len(exc["frames"]) == 1
    assert "runner.py" not in exc["text"]
    assert events[-1] == {"ev": "done", "ok": False}


def test_variables_event_lists_user_globals_before_done(runner, tmp_path):
    path = write_script(
        tmp_path,
        """
        import os
        nom = "Zoé"
        liste = [1, 2]
        long_text = "a" * 500
        """,
    )
    events = runner.run_cmd({"cmd": "run", "path": path})
    assert events[-1]["ev"] == "done"
    assert events[-2]["ev"] == "variables"
    items = {i["name"]: i for i in events[-2]["items"]}
    assert set(items) == {"nom", "liste", "long_text"}  # no dunders, no `os` module
    assert items["nom"] == {"name": "nom", "type": "str", "repr": "'Zoé'"}
    assert items["liste"]["type"] == "list"
    assert len(items["long_text"]["repr"]) <= 200


def test_sigint_ends_run_with_keyboard_interrupt(runner, tmp_path):
    path = write_script(tmp_path, "print('go', flush=True)\nwhile True:\n    pass\n")
    runner.send({"cmd": "run", "path": path})
    runner.until("output")
    runner.proc.send_signal(signal.SIGINT)
    events = runner.until("done")
    assert "KeyboardInterrupt" in text_of(events)
    assert events[-1] == {"ev": "done", "ok": False}
    events = runner.run_cmd({"cmd": "exec", "code": "2 * 3"})
    assert text_of(events).strip() == "6"


def test_mplbackend_defaults_to_macosx(runner):
    events = runner.run_cmd(
        {"cmd": "exec", "code": "import os; print(os.environ.get('MPLBACKEND'))"}
    )
    assert text_of(events).strip() in ("macosx", os.environ.get("MPLBACKEND", "macosx"))


def test_user_code_runs_on_main_thread(runner, tmp_path):
    path = write_script(
        tmp_path,
        "import threading\nprint(threading.current_thread() is threading.main_thread())\n",
    )
    events = runner.run_cmd({"cmd": "run", "path": path})
    assert text_of(events).strip() == "True"


def test_runner_exits_when_ide_disconnects(tmp_path):
    h = Harness(tmp_path)
    h.conn.close()
    deadline = time.time() + 5
    while h.proc.poll() is None and time.time() < deadline:
        time.sleep(0.05)
    assert h.proc.poll() == 0
    h.close()


def test_rerun_picks_up_edited_sibling_module(runner, tmp_path):
    helper = tmp_path / "edited_mod.py"
    helper.write_text("VALUE = 1\n", encoding="utf-8")
    path = write_script(tmp_path, "import edited_mod\nprint(edited_mod.VALUE)\n")
    assert text_of(runner.run_cmd({"cmd": "run", "path": path})).strip() == "1"
    helper.write_text("VALUE = 2\n", encoding="utf-8")
    assert text_of(runner.run_cmd({"cmd": "run", "path": path})).strip() == "2"


def test_variables_repr_of_huge_container_is_bounded(runner):
    events = runner.run_cmd({"cmd": "exec", "code": "big = list(range(10_000_000))"})
    items = {i["name"]: i for i in next(e for e in events if e["ev"] == "variables")["items"]}
    assert items["big"]["type"] == "list"
    assert len(items["big"]["repr"]) <= 200
    assert items["big"]["repr"].startswith("[0, 1, 2")


def test_variables_do_not_repr_every_element_of_a_container(runner):
    setup = (
        "class C:\n    calls = 0\n    def __repr__(self):\n"
        "        C.calls += 1\n        return 'c'\n\n"
        "items = [C() for _ in range(5000)]\n"
    )
    runner.run_cmd({"cmd": "exec", "code": setup})
    events = runner.run_cmd({"cmd": "exec", "code": "print(C.calls)"})
    assert int(text_of(events)) < 100  # reprlib shows a few dozen elements, not 5000


def test_sys_path_keeps_one_user_folder_and_the_stdlib(runner, tmp_path):
    first = tmp_path / "a"
    second = tmp_path / "b"
    first.mkdir()
    second.mkdir()
    script = "import sys, json\nprint(sys.path[0])\nprint(len(sys.path))\n"
    out1 = text_of(runner.run_cmd({"cmd": "run", "path": write_script(first, script)})).split()
    out2 = text_of(runner.run_cmd({"cmd": "run", "path": write_script(second, script)})).split()
    assert os.path.realpath(out1[0]) == os.path.realpath(first)
    assert os.path.realpath(out2[0]) == os.path.realpath(second)
    assert out1[1] == out2[1]  # the previous folder was replaced, not accumulated


def test_variables_repr_failure_falls_back(runner):
    code = "class Bad:\n    def __repr__(self):\n        raise RuntimeError\n\nbad = Bad()\n"
    events = runner.run_cmd({"cmd": "exec", "code": code})
    items = {i["name"]: i for i in next(e for e in events if e["ev"] == "variables")["items"]}
    assert items["bad"]["repr"] == "<repr() a échoué>"
