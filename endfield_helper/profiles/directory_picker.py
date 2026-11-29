"""Select a Chrome subprofile inside an existing browser data root."""

from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, OptionList, Static
from textual.widgets.option_list import Option


class ChromeProfilePicker(ModalScreen[str | None]):
    """Return a directory name relative to the browser data root."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    ChromeProfilePicker { align: center middle; }
    ChromeProfilePicker > Vertical {
        width: 54; max-width: 100%; height: auto; max-height: 100%;
        padding: 1 2; background: $surface;
    }
    ChromeProfilePicker OptionList { height: auto; max-height: 10; }
    """

    def __init__(self, root: Path, directories: list[str]) -> None:
        super().__init__()
        self.root = root
        self.directories = directories

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(f"Chrome profiles in\n{self.root}", markup=False)
            yield OptionList(
                *(Option(Text(name), id=name) for name in self.directories),
                id="chrome-profile-options",
            )
            yield Button("Cancel", id="cancel-profile-picker")

    @on(OptionList.OptionSelected)
    def select_profile(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    @on(Button.Pressed, "#cancel-profile-picker")
    def action_cancel(self) -> None:
        self.dismiss(None)
