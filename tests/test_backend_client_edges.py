"""Edge cases for PythonClient's debug API: empty input, long paths, concurrent calls."""

import tempfile

import pytest
from test_backend_debug_client import ADD, WAIT_MS, finish_after, pause_after, script

from edupymac.backend.client import PythonClient


@pytest.fixture
def client(qtbot):
    c = PythonClient()
    with qtbot.waitSignal(c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"):
        c.start()
    yield c
    c.shutdown()


# --- long paths -------------------------------------------------------------------------


def test_starts_even_when_the_temp_folder_path_is_very_long(qtbot, tmp_path, monkeypatch):
    """macOS limits AF_UNIX paths to 104 bytes: the socket must not live under a long TMPDIR."""
    long_tmp = tmp_path / ("t" * 100)
    long_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(long_tmp))
    c = PythonClient()
    try:
        with qtbot.waitSignal(
            c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"
        ):
            c.start()
        assert c.state == "ready"
    finally:
        c.shutdown()


def test_debug_a_file_with_a_very_long_path(qtbot, client, tmp_path):
    folder = tmp_path
    for i in range(5):
        folder = folder / f"un dossier d'élève assez long numéro {i} pour dépasser"
    folder.mkdir(parents=True)
    path = script(folder)
    assert len(path) > 300
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    assert (event["file"], event["line"]) == (path, 5)


# --- empty input ------------------------------------------------------------------------


def test_debug_file_without_breakpoints_runs_to_the_end(qtbot, client, tmp_path):
    path = script(tmp_path)
    paused = []
    client.paused.connect(paused.append)
    assert finish_after(qtbot, client, lambda: client.debug_file(path, {})) is True
    assert paused == []
    assert client.state == "ready"


def test_clearing_breakpoints_while_paused_lets_resume_finish(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {4, 6}}))
    client.set_breakpoints(path, set())
    assert finish_after(qtbot, client, client.resume) is True


def test_set_watches_and_breakpoints_before_start_are_harmless(qtbot, tmp_path):
    c = PythonClient()
    try:
        c.set_breakpoints("/nulle/part.py", {1})  # no process yet: nothing to send to
        c.set_watches(["2*x"])
        with qtbot.waitSignal(
            c.state_changed, timeout=WAIT_MS, check_params_cb=lambda s: s == "ready"
        ):
            c.start()
        path = script(tmp_path)
        event = pause_after(qtbot, c, lambda: c.debug_file(path, {path: {5}}))
        assert event["watches"] == [{"expr": "2*x", "repr": "2"}]
    finally:
        c.shutdown()


def test_empty_watch_list_clears_the_watches(qtbot, client, tmp_path):
    path = script(tmp_path)
    client.set_watches(["x"])
    client.set_watches([])
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    assert event["watches"] == []


# --- argument types ---------------------------------------------------------------------


def test_run_to_accepts_a_line_given_as_text(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {4}}))
    assert pause_after(qtbot, client, lambda: client.run_to(path, "6"))["line"] == 6


def test_breakpoints_given_as_text_are_sent_as_numbers(qtbot, client, tmp_path):
    path = script(tmp_path)
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: {"5"}}))
    assert event["line"] == 5


def test_thousands_of_breakpoints_still_pause_on_the_first_hit(qtbot, client, tmp_path):
    path = script(tmp_path)
    lines = set(range(5, 10_000))
    event = pause_after(qtbot, client, lambda: client.debug_file(path, {path: lines}))
    assert event["line"] == 5


# --- concurrent calls -------------------------------------------------------------------


def test_repeated_step_over_while_paused_steps_once(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {4}}))

    def hammer():
        for _ in range(5):
            client.step_over()

    assert pause_after(qtbot, client, hammer)["line"] == 5


def test_debug_twice_in_a_row_starts_a_single_run(qtbot, client, tmp_path):
    path = script(tmp_path)
    events = []
    client.paused.connect(events.append)

    def twice():
        client.debug_file(path, {path: {5}})
        client.debug_file(path, {path: {4}})

    pause_after(qtbot, client, twice)
    assert [e["line"] for e in events] == [5]
    assert finish_after(qtbot, client, client.resume) is True
    assert [e["line"] for e in events] == [5]


def test_step_and_stop_together_end_the_run(qtbot, client, tmp_path):
    path = script(tmp_path, "input()\n" + ADD)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {1}}))

    def step_then_stop():
        client.step_over()  # now busy, waiting on input()
        client.stop()

    assert finish_after(qtbot, client, step_then_stop) is False
    qtbot.waitUntil(lambda: client.state == "ready", timeout=WAIT_MS)


def test_debug_file_while_paused_sends_nothing(qtbot, client, tmp_path):
    """Ignored unless ready: not even the watches go out (they would trigger a fresh pause)."""
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    events = []
    client.paused.connect(lambda e: events.append("paused"))
    client.output.connect(lambda text, _stream: events.append(text))
    client.debug_file(path, {path: {4}})
    client.run_code("print('marqueur')")  # answered by output, then one fresh pause
    qtbot.waitUntil(lambda: events[-1:] == ["paused"] and "marqueur" in events, timeout=WAIT_MS)
    assert events.count("paused") == 1
    assert events.index("marqueur") < events.index("paused")


def test_stop_while_paused_arms_the_kill_fallback(qtbot, client, tmp_path):
    path = script(tmp_path)
    pause_after(qtbot, client, lambda: client.debug_file(path, {path: {5}}))
    with qtbot.waitSignal(client.finished, timeout=WAIT_MS):
        client.stop()
        assert client._stop_timer.isActive()  # a runner that ignores debug_quit gets killed
    assert not client._stop_timer.isActive()  # ``done`` disarms it
