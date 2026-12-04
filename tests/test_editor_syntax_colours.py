"""Syntax colours: strings, f-strings and their {expressions}, builtins, Python 3 keywords."""

import pytest
from PyQt6.Qsci import QsciLexerPython as L
from PyQt6.Qsci import QsciScintilla

from edupymac.editor import CodeEditor

STYLE_BADBRACE = 35  # Scintilla's style for an unmatched bracket
CODE = 'print(f"Bonjour {nom} !", True, len(x))\n'


@pytest.fixture
def editor(qtbot):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    editor.setText(CODE)
    editor.SendScintilla(QsciScintilla.SCI_COLOURISE, 0, -1)
    return editor


def style_of(editor: CodeEditor, word: str, occurrence: int = 0) -> int:
    index = CODE.index(word)
    for _ in range(occurrence):
        index = CODE.index(word, index + 1)
    return editor.SendScintilla(QsciScintilla.SCI_GETSTYLEAT, index)


def colour(editor: CodeEditor, style: int) -> str:
    return editor.lexer().color(style).name()


@pytest.mark.parametrize("theme", ["sombre", "clair"])
def test_fstring_text_is_string_coloured_and_its_expression_stands_out(editor, theme):
    editor.set_theme(theme)
    text = colour(editor, style_of(editor, "Bonjour"))
    assert text == colour(editor, L.DoubleQuotedString)
    inside = colour(editor, style_of(editor, "nom"))
    assert inside != text
    assert inside != colour(editor, L.Default)


def test_builtins_and_python3_keywords_are_coloured(editor):
    assert style_of(editor, "print") == L.HighlightedIdentifier
    assert style_of(editor, "len") == L.HighlightedIdentifier
    assert style_of(editor, "True") == L.Keyword
    default = colour(editor, L.Default)
    assert colour(editor, L.HighlightedIdentifier) not in (default, colour(editor, L.Keyword))


def test_an_unmatched_bracket_is_red(editor):
    bad = editor.SendScintilla(QsciScintilla.SCI_STYLEGETFORE, STYLE_BADBRACE)
    red, green, blue = bad & 0xFF, (bad >> 8) & 0xFF, (bad >> 16) & 0xFF
    assert red > 200 and green < 100 and blue < 100
