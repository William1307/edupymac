from edupymac.settings import DEFAULT_FONT_SIZE, MAX_FONT_SIZE, MAX_RECENT_FILES, MIN_FONT_SIZE


def test_font_size_default_and_clamping(settings):
    assert settings.font_size() == DEFAULT_FONT_SIZE
    settings.set_font_size(1000)
    assert settings.font_size() == MAX_FONT_SIZE
    settings.set_font_size(-5)
    assert settings.font_size() == MIN_FONT_SIZE


def test_font_size_signal(qtbot, settings):
    with qtbot.waitSignal(settings.font_size_changed) as blocker:
        settings.set_font_size(20)
    assert blocker.args == [20]


def test_recent_files_dedup_and_limit(settings):
    for i in range(MAX_RECENT_FILES + 3):
        settings.add_recent_file(f"/f{i}.py")
    settings.add_recent_file("/f5.py")
    files = settings.recent_files()
    assert len(files) == MAX_RECENT_FILES
    assert files[0] == "/f5.py"
    assert files.count("/f5.py") == 1


def test_single_recent_file_round_trip(settings):
    settings.add_recent_file("/only.py")
    assert settings.recent_files() == ["/only.py"]


def test_theme_defaults_to_automatique_and_persists(settings, qtbot):
    assert settings.theme() == "automatique"
    with qtbot.waitSignal(settings.theme_changed) as blocker:
        settings.set_theme("clair")
    assert blocker.args == ["clair"]
    assert settings.theme() == "clair"


def test_unknown_theme_is_rejected(settings):
    import pytest

    with pytest.raises(ValueError):
        settings.set_theme("rose")


def test_author_is_stripped(settings):
    assert settings.author() == ""
    settings.set_author("  Ada  ")
    assert settings.author() == "Ada"


def test_reset_forgets_everything_and_tells_the_ui(qtbot, settings):
    settings.set_font_size(20)
    settings.set_theme("clair")
    settings.set_author("Ada")
    settings.add_recent_file("/tmp/a.py")
    with (
        qtbot.waitSignal(settings.font_size_changed) as font,
        qtbot.waitSignal(settings.theme_changed) as theme,
        qtbot.waitSignal(settings.recent_files_changed),
    ):
        settings.reset()
    assert font.args == [DEFAULT_FONT_SIZE]
    assert theme.args == ["automatique"]
    assert (settings.font_size(), settings.theme(), settings.author()) == (
        DEFAULT_FONT_SIZE,
        "automatique",
        "",
    )
    assert settings.recent_files() == []
