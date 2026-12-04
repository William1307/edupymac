"""Completion popup: a rounded macOS-style list of names, with a short info line under it."""

from __future__ import annotations

import html
from dataclasses import replace

from PyQt6.QtCore import QModelIndex, QPoint, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QKeyEvent,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
)

from edupymac.completion.engine import Completion

# Pixels between the text cursor and the popup, so the typed text stays readable.
CURSOR_GAP = 8

# jedi's type names, as shown to students (French UI).
TYPE_LABELS = {
    "function": "fonction",
    "class": "classe",
    "module": "module",
    "keyword": "mot-clé",
    "instance": "variable",
    "statement": "",  # jedi's catch-all (e.g. random.randint): saying nothing beats "statement"
    "param": "paramètre",
    "property": "propriété",
    "path": "fichier",
}
# Badge letter and colour per jedi type, like Xcode's completion list.
_BADGES = {
    "function": ("f", "#8e5bd8"),
    "class": ("C", "#2f9e6e"),
    "module": ("M", "#c9822b"),
    "keyword": ("k", "#d1477a"),
    "instance": ("v", "#3b82c4"),
    "statement": ("v", "#3b82c4"),
    "param": ("p", "#6b7280"),
    "property": ("p", "#3b82c4"),
    "path": ("/", "#6b7280"),
}
_DEFAULT_BADGE = ("•", "#6b7280")

RADIUS = 10  # panel corners
ROW_HEIGHT = 24
VISIBLE_ROWS = 8
MIN_WIDTH, MAX_WIDTH = 240, 460
SUMMARY_MAX = 180  # characters of docstring shown under the list


def type_label(kind: str) -> str:
    """French label for a jedi completion type."""
    return TYPE_LABELS.get(kind, kind)


def doc_text(name: str, signature: str, docstring: str) -> str:
    """The signature, then the docstring without a repeated signature."""
    head = signature or name
    body = docstring.strip()
    if signature and body.startswith(signature):
        body = body[len(signature) :].strip()
    return f"{head}\n\n{body}" if body else head


def summary(name: str, signature: str, docstring: str) -> tuple[str, str]:
    """``(signature, first paragraph of the docstring)``, the paragraph cut to a few lines."""
    head, _, body = doc_text(name, signature, docstring).partition("\n\n")
    first = " ".join(body.split("\n\n")[0].split())
    if len(first) > SUMMARY_MAX:
        first = first[: SUMMARY_MAX - 1].rstrip() + "…"
    return head, first


def _is_dark(palette: QPalette) -> bool:
    return palette.color(QPalette.ColorRole.Base).lightness() < 128


def _name_font() -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(12)
    return font


class _RowDelegate(QStyledItemDelegate):
    """Paints a row: kind badge, name (typed part in bold), French kind on the right."""

    def __init__(self, popup: CompletionPopup) -> None:
        super().__init__(popup)
        self._popup = popup

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), ROW_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        c: Completion = index.data(Qt.ItemDataRole.UserRole)
        palette = QApplication.palette()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        rect = QRectF(option.rect).adjusted(4, 1, -4, -1)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(palette.color(QPalette.ColorRole.Highlight))
            painter.drawRoundedRect(rect, 5, 5)

        letter, colour = _BADGES.get(c.type, _DEFAULT_BADGE)
        badge = QRectF(rect.left() + 6, rect.center().y() - 8, 16, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(badge, 4, 4)
        bold = QFont(option.font)
        bold.setBold(True)
        bold.setPointSize(10)
        painter.setFont(bold)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, letter)

        text_colour = (
            palette.color(QPalette.ColorRole.HighlightedText)
            if selected
            else palette.color(QPalette.ColorRole.Text)
        )
        muted = QColor(text_colour)
        muted.setAlphaF(0.6)
        label = type_label(c.type)
        right = rect.right() - 8
        if label:
            small = QFont(option.font)
            small.setPointSize(11)
            painter.setFont(small)
            painter.setPen(muted)
            width = QFontMetrics(small).horizontalAdvance(label)
            painter.drawText(
                QRectF(right - width, rect.top(), width, rect.height()),
                Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            right -= width + 12

        prefix = self._popup.typed_prefix()
        # jedi matches regardless of case: bold "Print" in PrintError after typing "pri".
        typed = c.name[: len(prefix)] if c.name.lower().startswith(prefix.lower()) else ""
        x = badge.right() + 8
        for part, is_typed in ((typed, True), (c.name[len(typed) :], False)):
            if not part:
                continue
            font = _name_font()
            font.setBold(is_typed)
            painter.setFont(font)
            painter.setPen(text_colour)
            metrics = QFontMetrics(font)
            part = metrics.elidedText(part, Qt.TextElideMode.ElideRight, int(max(0, right - x)))
            painter.drawText(
                QRectF(x, rect.top(), right - x, rect.height()), Qt.AlignmentFlag.AlignVCenter, part
            )
            x += metrics.horizontalAdvance(part)
        painter.restore()


class CompletionPopup(QFrame):
    """Floating list of completions. It never takes focus: owners forward keys to it."""

    accepted = pyqtSignal(Completion)
    details_requested = pyqtSignal(Completion)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)  # for round corners
        self._all: list[Completion] = []
        self._prefix = ""
        self._requested: set[str] = set()
        self._loaded: set[str] = set()
        self._info_text = ""
        self._list = QListWidget()
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.setFrameShape(QFrame.Shape.NoFrame)
        self._list.setItemDelegate(_RowDelegate(self))
        self._list.setUniformItemSizes(True)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._info = QLabel()
        self._info.setObjectName("completion_info")
        self._info.setWordWrap(True)
        self._info.setTextFormat(Qt.TextFormat.RichText)
        info_font = QApplication.font()
        info_font.setPointSize(11)
        self._info.setFont(info_font)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 5, 4, 5)
        layout.setSpacing(4)
        layout.addWidget(self._list)
        layout.addWidget(self._info)
        self._list.currentRowChanged.connect(self._update_doc)

    # ------------------------------------------------------------------ public API

    def show_completions(self, items: list[Completion], global_pos: QPoint) -> None:
        """Show ``items`` with the top-left corner at ``global_pos``."""
        self._all = list(items)
        self._requested = set()
        self._loaded = set()
        first = self._all[0] if self._all else None
        # jedi's ``complete`` is what is left to type: the rest is the typed prefix.
        self._prefix = first.name[: len(first.name) - len(first.complete)] if first else ""
        self._restyle()
        self.setFixedWidth(self._width_for(self._all))
        if not self._fill(self._all):
            self.close()
            return
        self.move(global_pos)
        self.show()

    def filter(self, prefix: str) -> None:
        """Keep the candidates starting with ``prefix``; close when none is left."""
        self._prefix = prefix
        if not self._fill([c for c in self._all if c.name.startswith(prefix)]):
            self.close()

    def set_details(self, name: str, signature: str, docstring: str) -> None:
        """Store lazily loaded details for the candidate called ``name``."""
        self._loaded.add(name)
        for index, c in enumerate(self._all):
            if c.name == name:
                self._all[index] = replace(c, signature=signature, docstring=docstring)
        for row in range(self._list.count()):
            item = self._list.item(row)
            c = item.data(Qt.ItemDataRole.UserRole)
            if c.name == name:
                item.setData(
                    Qt.ItemDataRole.UserRole, replace(c, signature=signature, docstring=docstring)
                )
        current = self.current_completion()
        if current is not None and current.name == name:
            self._update_doc(self._list.currentRow())

    def has_focus(self) -> bool:
        """Whether the focus moved to the popup itself (so its owner must not close it)."""
        # A WindowDoesNotAcceptFocus window that still gets focus is the focus window,
        # but never the active window.
        return QApplication.activeWindow() is self or (
            self.windowHandle() is not None and QApplication.focusWindow() is self.windowHandle()
        )

    def count(self) -> int:
        """Number of candidates currently listed."""
        return self._list.count()

    def current_completion(self) -> Completion | None:
        """The selected candidate."""
        item = self._list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def typed_prefix(self) -> str:
        """The part of the name already typed, drawn in bold."""
        return self._prefix

    def docstring_text(self) -> str:
        """The info line under the list, as plain text: signature, then a short summary."""
        return self._info_text

    def handle_key(self, event: QKeyEvent) -> bool:
        """Process a navigation key. Return True when the popup consumed it."""
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            step = 1 if key == Qt.Key.Key_Down else -1
            row = max(0, min(self._list.count() - 1, self._list.currentRow() + step))
            self._list.setCurrentRow(row)
            return True
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            current = self.current_completion()
            self.close()
            if current is not None:
                self.accepted.emit(current)
            return True
        if key == Qt.Key.Key_Escape:
            self.close()
            return True
        return False

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.handle_key(event):
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        """A rounded panel with a hairline border; macOS adds the shadow."""
        palette = QApplication.palette()
        dark = _is_dark(palette)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)
        painter.fillPath(path, QColor("#2a2a30") if dark else QColor("#ffffff"))
        painter.setPen(QPen(QColor(255, 255, 255, 40) if dark else QColor(0, 0, 0, 45), 1))
        painter.drawPath(path)

    # ------------------------------------------------------------------ helpers

    def _restyle(self) -> None:
        """Follow the current theme (sombre or clair)."""
        dark = _is_dark(QApplication.palette())
        line = "rgba(255,255,255,0.10)" if dark else "rgba(0,0,0,0.10)"
        handle = "rgba(255,255,255,0.25)" if dark else "rgba(0,0,0,0.25)"
        self.setStyleSheet(
            f"""
            QListWidget {{ background: transparent; outline: none; }}
            QLabel#completion_info {{ border-top: 1px solid {line}; padding: 5px 8px 1px 8px; }}
            QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {handle}; border-radius: 2px;
                min-height: 20px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page,
            QScrollBar::sub-page {{ height: 0; background: none; }}
            """
        )

    @staticmethod
    def _width_for(items: list[Completion]) -> int:
        bold = _name_font()
        bold.setBold(True)
        name_metrics = QFontMetrics(bold)
        small = QApplication.font()
        small.setPointSize(11)
        label_metrics = QFontMetrics(small)
        widest = max(
            (
                name_metrics.horizontalAdvance(c.name)
                + label_metrics.horizontalAdvance(type_label(c.type))
                for c in items
            ),
            default=0,
        )
        # margins + badge + gaps + scrollbar
        return max(MIN_WIDTH, min(MAX_WIDTH, widest + 80))

    def _fill(self, items: list[Completion]) -> bool:
        self._list.clear()
        for c in items:
            item = QListWidgetItem(c.name)
            item.setData(Qt.ItemDataRole.UserRole, c)
            self._list.addItem(item)
        rows = min(len(items), VISIBLE_ROWS)
        self._list.setFixedHeight(rows * ROW_HEIGHT + 2)
        if items:
            self._list.setCurrentRow(0)
        else:
            self._set_info("", "")
        return bool(items)

    def _update_doc(self, _row: int) -> None:
        c = self.current_completion()
        if c is None:
            self._set_info("", "")
            return
        if not c.signature and not c.docstring and c.name not in self._loaded:
            self._set_info("", "")
            if c.name not in self._requested:
                self._requested.add(c.name)
                self.details_requested.emit(c)
            return
        self._set_info(*summary(c.name, c.signature, c.docstring))

    def _set_info(self, head: str, text: str) -> None:
        self._info_text = f"{head}\n{text}" if text else head
        if not head:
            self._info.hide()
        else:
            muted = "rgba(255,255,255,0.6)" if _is_dark(QApplication.palette()) else "#6e6e73"
            mono = html.escape(_name_font().family())
            style = f"font-family:'{mono}'; font-size:11pt"
            parts = [f'<span style="{style}">{html.escape(head)}</span>']
            if text:
                parts.append(f"<span style='color:{muted}'>{html.escape(text)}</span>")
            self._info.setText("<br>".join(parts))
            self._info.show()
        self._fit_height()

    def _fit_height(self) -> None:
        # adjustSize() underestimates the wrapped info label: ask the layout for this width.
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))
