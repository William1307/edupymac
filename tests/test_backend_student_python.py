import sys

from edupymac.backend import student_python


def test_development_uses_the_running_interpreter():
    assert student_python() == sys.executable


def test_packaged_app_uses_the_bundled_interpreter(tmp_path):
    contents = tmp_path / "edupymac.app" / "Contents"
    stub = contents / "MacOS" / "edupymac"
    bundled = contents / "Resources" / "student-python" / "bin" / "python3"
    for path in (stub, bundled):
        path.parent.mkdir(parents=True)
        path.touch()
    assert student_python(str(stub)) == str(bundled.resolve())
