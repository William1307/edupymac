"""Preferences model: font size, editor theme and author name."""

from __future__ import annotations

from dataclasses import dataclass

THEMES = ("automatique", "sombre", "clair")
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 40


@dataclass
class Preferences:
    """User preferences. Values are normalised on every assignment."""

    font_size: int = 13
    theme: str = "automatique"  # follows the macOS light/dark setting
    author: str = ""  # empty: the login name is used in the new-file header

    def __setattr__(self, name: str, value: object) -> None:
        if name == "font_size":
            value = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, int(value)))  # type: ignore[call-overload]
        elif name == "theme" and value not in THEMES:
            raise ValueError(f"unknown theme: {value!r}")
        super().__setattr__(name, value)
