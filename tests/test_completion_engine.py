import pytest

from edupymac.completion import (
    Completion,
    CompletionEngine,
    complete,
    completion_details,
    signature_help,
)
from edupymac.completion.engine import EAGER_DETAILS


def names(items):
    return [c.name for c in items]


def test_complete_module_attribute():
    src = "import random\nrandom.ra"
    items = complete(src, 2, 9)
    assert {"randint", "randrange"} <= set(names(items))
    randint = next(c for c in items if c.name == "randint")
    assert randint.complete == "ndint"
    assert randint.type
    assert any(c.type == "function" for c in complete("import os\nos.pa", 2, 5))


def test_complete_local_defined_above():
    src = "def carre(x):\n    return x * x\n\ncar"
    assert "carre" in names(complete(src, 4, 3))


def test_extra_names_merged_without_duplicates():
    src = "def carre(x):\n    return x\n\ncar"
    extra = [("carre", "function"), ("carton", "int"), ("zzz", "int")]
    items = complete(src, 4, 3, extra_names=extra)
    assert names(items).count("carre") == 1
    carton = next(c for c in items if c.name == "carton")
    assert carton.complete == "ton"
    assert carton.type == "int"
    assert "zzz" not in names(items)


@pytest.mark.parametrize("line,col", [(99, 0), (1, 500), (-3, -3)])
def test_complete_garbage_returns_empty(line, col):
    assert complete("x = (", line, col) == []


def test_complete_swallows_jedi_errors(monkeypatch):
    import jedi

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(jedi, "Script", boom)
    assert complete("import os\nos.", 2, 3) == []


def test_signature_help_builtin():
    text = signature_help("print(", 1, 6)
    assert text is not None
    assert text.startswith("print(")


def test_signature_help_local_function_with_docstring():
    src = (
        'def carre(x):\n    """Retourne x au carré.\n\n    Détails."""\n    return x * x\n\ncarre('
    )
    text = signature_help(src, 7, 6)
    assert text is not None
    assert text.splitlines()[0] == "carre(x)"
    assert "Retourne x au carré." in text
    assert "Détails" not in text


def test_signature_help_none_outside_call():
    assert signature_help("x = 1", 1, 5) is None


def test_engine_answers_off_thread(qtbot):
    engine = CompletionEngine()
    try:
        with qtbot.waitSignal(engine.completions_ready, timeout=10000) as blocker:
            engine.request(7, "import random\nrandom.ra", 2, 9)
        request_id, items = blocker.args
        assert request_id == 7
        assert "randint" in names(items)
        assert all(isinstance(c, Completion) for c in items)
    finally:
        engine.shutdown()


def test_engine_signature(qtbot):
    engine = CompletionEngine()
    try:
        with qtbot.waitSignal(engine.signature_ready, timeout=10000) as blocker:
            engine.request_signature(3, "print(", 1, 6)
        assert blocker.args[0] == 3
        assert blocker.args[1].startswith("print(")
    finally:
        engine.shutdown()


def test_engine_shutdown_joins_thread():
    engine = CompletionEngine()
    engine.shutdown()
    assert not engine._thread.isRunning()


def test_complete_is_fast_on_big_modules_and_caps_eager_details():
    import time

    import jedi

    src = "import PyQt6.QtWidgets as w\nw."
    jedi.Script(src).complete(2, 2)  # warm jedi's module cache: the one-off load is not ours
    timings = []
    for _ in range(3):  # best of three: immune to a one-off CI hiccup
        start = time.perf_counter()
        items = complete(src, 2, 2)
        timings.append(time.perf_counter() - start)
    assert min(timings) < 0.5
    assert len(items) > 100
    assert all(c.docstring == "" and c.signature == "" for c in items[EAGER_DETAILS:])


def test_complete_fills_details_for_first_candidates():
    items = complete("import os\nos.", 2, 3)
    assert any(c.docstring for c in items[:EAGER_DETAILS])


def test_completion_details_for_one_name():
    sig, doc = completion_details("import random\nrandom.ra", 2, 9, "randint")
    assert sig.startswith("randint(")
    assert "random integer" in doc.lower()
    assert completion_details("import random\nrandom.ra", 2, 9, "nope") == ("", "")


def test_engine_details_arrive_off_thread(qtbot):
    engine = CompletionEngine()
    try:
        with qtbot.waitSignal(engine.details_ready, timeout=10000) as blocker:
            engine.request_details(5, "import random\nrandom.ra", 2, 9, "randint")
        assert blocker.args[0] == 5
        assert blocker.args[1].startswith("randint(")
        assert "random integer" in blocker.args[2].lower()
    finally:
        engine.shutdown()
