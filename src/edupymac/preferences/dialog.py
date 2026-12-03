"""The Options dialog."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .model import MAX_FONT_SIZE, MIN_FONT_SIZE, THEMES, Preferences


class PreferencesDialog(QDialog):
    """Edits a copy of the given preferences; `preferences()` returns the edited values."""

    def __init__(self, prefs: Preferences, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Options")

        self._font_size = QSpinBox()
        self._font_size.setRange(MIN_FONT_SIZE, MAX_FONT_SIZE)
        self._font_size.setValue(prefs.font_size)

        self._theme = QComboBox()
        self._theme.addItems([t.capitalize() for t in THEMES])
        self._theme.setCurrentIndex(THEMES.index(prefs.theme))

        self._author = QLineEdit(prefs.author)

        form = QFormLayout()
        form.addRow("Taille de la police", self._font_size)
        form.addRow("Thème de l'éditeur", self._theme)
        form.addRow("Nom de l'auteur (en-tête des nouveaux fichiers)", self._author)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annuler")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def preferences(self) -> Preferences:
        """Return the values currently shown in the dialog."""
        return Preferences(
            font_size=self._font_size.value(),
            theme=THEMES[self._theme.currentIndex()],
            author=self._author.text().strip(),
        )

    def focus_theme(self) -> None:
        """Put the focus on the theme choice (used by Affichage → Styles…)."""
        self._theme.setFocus()
