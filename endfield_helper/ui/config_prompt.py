"""Confirm workspace saves and protect unsaved edits on quit."""

from pathlib import Path
from typing import ClassVar, Literal

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

type ConfigChoice = Literal["save", "discard", "cancel"]


class ConfigPrompt(ModalScreen[ConfigChoice]):
    """Collect one decision about pending workspace edits."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    CSS = """
    ConfigPrompt { align: center middle; }
    ConfigPrompt > Vertical {
        width: 68; max-width: 100%; height: auto;
        padding: 1 2; background: $surface;
    }
    ConfigPrompt Static { margin-bottom: 1; }
    ConfigPrompt Horizontal { height: auto; }
    ConfigPrompt Button { width: 1fr; min-width: 6; margin-right: 1; }
    """

    def __init__(self, path: Path | None, *, quitting: bool) -> None:
        super().__init__()
        self.path = path
        self.quitting = quitting

    def compose(self) -> ComposeResult:
        if self.path is None:
            message = "Quit and discard edits? This workspace is in memory."
        elif self.quitting:
            message = f"Save changes before quitting?\n{self.path}"
        else:
            message = f"Save changes to this file?\n{self.path}"
        with Vertical():
            yield Static(message, markup=False)
            with Horizontal():
                if self.path is not None:
                    yield Button("Save", variant="primary", id="confirm-write")
                if self.quitting:
                    yield Button("Don’t Save", variant="error", id="discard-edits")
                yield Button("Cancel", id="cancel-prompt")

    def on_mount(self) -> None:
        self.query_one("#cancel-prompt", Button).focus()

    @on(Button.Pressed, "#confirm-write")
    def save(self) -> None:
        self.dismiss("save")

    @on(Button.Pressed, "#discard-edits")
    def discard(self) -> None:
        self.dismiss("discard")

    @on(Button.Pressed, "#cancel-prompt")
    def action_cancel(self) -> None:
        self.dismiss("cancel")
