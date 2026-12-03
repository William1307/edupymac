from edupymac.tools.output import OutputPanel


def test_append_text_adds_at_end(qtbot):
    panel = OutputPanel()
    qtbot.addWidget(panel)
    panel.append_text("a")
    panel.append_text("b\n")
    panel.append_text("c")
    assert panel.toPlainText() == "ab\nc"


def test_panel_is_read_only(qtbot):
    panel = OutputPanel()
    qtbot.addWidget(panel)
    assert panel.isReadOnly()


def test_stays_scrolled_to_bottom(qtbot):
    panel = OutputPanel()
    qtbot.addWidget(panel)
    panel.resize(300, 100)
    panel.show()
    for i in range(200):
        panel.append_text(f"ligne {i}\n")
    bar = panel.verticalScrollBar()
    assert bar.maximum() > 0
    assert bar.value() == bar.maximum()


def test_clear_output(qtbot):
    panel = OutputPanel()
    qtbot.addWidget(panel)
    panel.append_text("x")
    panel.clear_output()
    assert panel.toPlainText() == ""


def test_set_font_size(qtbot):
    panel = OutputPanel()
    qtbot.addWidget(panel)
    panel.set_font_size(21)
    assert panel.font().pointSize() == 21
