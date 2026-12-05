"""Side and bottom panels: code explorer, file explorer, variables."""

from edupymac.panels.file_explorer import FileExplorer
from edupymac.panels.messages import MessagesPanel
from edupymac.panels.outline import OutlineNode, OutlinePanel, parse_outline
from edupymac.panels.variables import VariablesPanel

__all__ = [
    "FileExplorer",
    "MessagesPanel",
    "OutlineNode",
    "OutlinePanel",
    "VariablesPanel",
    "parse_outline",
]
