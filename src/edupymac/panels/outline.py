"""Explorateur de code: an outline tree of the current Python file."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem

_LINE_ROLE = Qt.ItemDataRole.UserRole


@dataclass
class OutlineNode:
    """One entry of the outline. Lines are 1-based."""

    kind: str  # imports, import, globals, variable, function, class, method
    name: str
    line: int
    children: list[OutlineNode] = field(default_factory=list)


def _parse_tree(source: str) -> ast.Module:
    """Parse source, dropping lines from a syntax error onwards until it parses."""
    lines = source.splitlines()
    while True:
        try:
            return ast.parse("\n".join(lines))
        except SyntaxError as exc:
            if not lines:
                return ast.Module(body=[], type_ignores=[])
            # Cut at the error line; always shrink so the loop terminates.
            cut = min((exc.lineno or len(lines)) - 1, len(lines) - 1)
            lines = lines[: max(cut, 0)]
        except (ValueError, RecursionError):
            return ast.Module(body=[], type_ignores=[])


def _target_names(target: ast.expr) -> list[ast.Name]:
    if isinstance(target, ast.Name):
        return [target]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [n for elt in target.elts for n in _target_names(elt)]
    if isinstance(target, ast.Starred):
        return _target_names(target.value)
    return []


def parse_outline(source: str) -> list[OutlineNode]:
    """Build the outline of ``source``; never raises."""
    tree = _parse_tree(source)
    imports: list[OutlineNode] = []
    variables: dict[str, OutlineNode] = {}
    defs: list[OutlineNode] = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(OutlineNode("import", alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            for alias in node.names:
                name = f"{module}{alias.name}" if module.endswith(".") else f"{module}.{alias.name}"
                imports.append(OutlineNode("import", name, node.lineno))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for name in _target_names(target):
                    variables.setdefault(name.id, OutlineNode("variable", name.id, name.lineno))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.append(OutlineNode("function", node.name, node.lineno))
        elif isinstance(node, ast.ClassDef):
            cls = OutlineNode("class", node.name, node.lineno)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cls.children.append(OutlineNode("method", item.name, item.lineno))
            defs.append(cls)

    result: list[OutlineNode] = []
    if imports:
        result.append(OutlineNode("imports", "Imports", imports[0].line, imports))
    if variables:
        group = list(variables.values())
        result.append(OutlineNode("globals", "Globals", group[0].line, group))
    return result + defs


_COLORS = {
    "imports": "#8e8e93",
    "import": "#8e8e93",
    "globals": "#ff9500",
    "variable": "#ff9500",
    "function": "#34c759",
    "class": "#0a84ff",
    "method": "#5ac8fa",
}


def _icon(kind: str) -> QIcon:
    pix = QPixmap(14, 14)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(_COLORS[kind]))
    painter.setPen(Qt.PenStyle.NoPen)
    if kind in ("imports", "globals"):
        painter.drawRoundedRect(1, 3, 12, 8, 2, 2)
    elif kind == "class":
        painter.drawRect(2, 2, 10, 10)
    else:
        painter.drawEllipse(2, 2, 10, 10)
    painter.end()
    return QIcon(pix)


class OutlinePanel(QTreeWidget):
    """Tree of imports, globals, functions and classes of a source file."""

    line_activated = pyqtSignal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.itemClicked.connect(self._on_activated)
        self.itemActivated.connect(self._on_activated)

    def set_source(self, text: str) -> None:
        """Rebuild the tree from ``text``."""
        self.clear()
        for node in parse_outline(text):
            self._add(self, node)
        self.expandAll()

    def clear_outline(self) -> None:
        """Remove every entry."""
        self.clear()

    def _add(self, parent, node: OutlineNode) -> None:
        item = QTreeWidgetItem(parent, [node.name])
        item.setIcon(0, _icon(node.kind))
        if node.kind not in ("imports", "globals"):
            item.setData(0, _LINE_ROLE, node.line)
        for child in node.children:
            self._add(item, child)

    def _on_activated(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        line = item.data(0, _LINE_ROLE)
        if line is not None:
            self.line_activated.emit(int(line))
