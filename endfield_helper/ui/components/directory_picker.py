"""Pick an existing directory from a Textual tree."""

from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DirectoryTree, Static, Tree


class FolderTree(DirectoryTree):
    """Keep files out of a folder picker."""

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return (path for path in paths if path.is_dir())


class DirectoryPicker(ModalScreen[Path | None]):
    """Browse from a known folder and choose the highlighted path."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    DirectoryPicker { align: center middle; }
    DirectoryPicker > Vertical {
        width: 72; max-width: 100%; height: 24; max-height: 100%;
        padding: 1 2; background: $surface;
    }
    DirectoryPicker DirectoryTree { height: 1fr; }
    DirectoryPicker Horizontal { height: auto; }
    DirectoryPicker Button { width: 1fr; min-width: 6; margin-right: 1; }
    #selected-folder { height: auto; color: $text-muted; }
    """

    def __init__(self, start: Path) -> None:
        super().__init__()
        self.folder = start

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("Choose browser data directory")
            yield FolderTree(self.folder, id="folder-tree")
            yield Static(str(self.folder), id="selected-folder", markup=False)
            with Horizontal():
                yield Button(
                    "Up", id="parent-folder", disabled=self.folder.parent == self.folder
                )
                yield Button("Choose", variant="primary", id="choose-folder")
                yield Button("Cancel", id="cancel-folder")

    def show_folder(self, path: Path) -> None:
        self.folder = path
        self.query_one("#selected-folder", Static).update(str(path))

    @on(Tree.NodeHighlighted, "#folder-tree")
    def highlight_folder(self, event: Tree.NodeHighlighted) -> None:
        if event.node.data is not None:
            self.show_folder(event.node.data.path)

    @on(Button.Pressed, "#parent-folder")
    def browse_parent(self) -> None:
        tree = self.query_one(FolderTree)
        parent = Path(tree.path).parent
        tree.path = parent
        self.show_folder(parent)
        self.query_one("#parent-folder", Button).disabled = parent.parent == parent
        tree.focus()

    @on(Button.Pressed, "#choose-folder")
    def choose(self) -> None:
        if self.folder.is_dir():
            self.dismiss(self.folder)
        else:
            self.notify("That directory is unavailable.", severity="error")

    @on(Button.Pressed, "#cancel-folder")
    def action_cancel(self) -> None:
        self.dismiss(None)
