"""jedi completion and calltips for the editor and the console."""

from edupymac.completion.console import ConsoleCompleter
from edupymac.completion.editor import EditorCompleter
from edupymac.completion.engine import (
    Completion,
    CompletionEngine,
    complete,
    completion_details,
    signature_help,
)
from edupymac.completion.popup import CompletionPopup

__all__ = [
    "Completion",
    "CompletionEngine",
    "CompletionPopup",
    "ConsoleCompleter",
    "EditorCompleter",
    "complete",
    "completion_details",
    "signature_help",
]
