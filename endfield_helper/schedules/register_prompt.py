"""Choose the linked tasks to register for the selected schedule."""

from collections.abc import Awaitable, Callable
from typing import ClassVar

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, SelectionList, Static

from endfield_helper.ui.components.check_list import CheckList


class RegisterPrompt(ModalScreen[list[str]]):
    """Choose which linked tasks to validate or register with the scheduler."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    CSS = """
    RegisterPrompt { align: center middle; }
    RegisterPrompt > VerticalScroll {
        width: 68; max-width: 100%; height: auto; max-height: 100%;
        padding: 1 2; background: $surface;
    }
    RegisterPrompt CheckList { height: auto; max-height: 10; margin: 1 0; }
    RegisterPrompt Horizontal { height: auto; }
    RegisterPrompt Button { width: 1fr; min-width: 8; }
    #validation-result { height: auto; }
    """

    def __init__(
        self,
        schedule_name: str,
        tasks: list[tuple[str, str]],
        backend_name: str,
        validate: Callable[[list[str]], Awaitable[str]],
    ) -> None:
        super().__init__()
        self.schedule_name = schedule_name
        self.tasks = tasks
        self.backend_name = backend_name
        self.validate_tasks = validate

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(
                f"Register {self.schedule_name} with {self.backend_name}", markup=False
            )
            yield CheckList(
                *((Text(name), task_id, True) for task_id, name in self.tasks),
                id="register-tasks",
            )
            with Horizontal():
                yield Button("Validate", id="validate-registration")
                yield Button("Register", variant="primary", id="confirm-registration")
                yield Button("Cancel", id="cancel-registration")
            yield Static("", id="validation-result", markup=False)

    @on(SelectionList.SelectedChanged, "#register-tasks")
    def selection_changed(self) -> None:
        self.query_one("#validation-result", Static).update("")
        self.refresh_actions()

    def refresh_actions(self) -> None:
        checklist = self.query_one(CheckList)
        unavailable = checklist.disabled or not checklist.selected
        self.query_one("#validate-registration", Button).disabled = unavailable
        self.query_one("#confirm-registration", Button).disabled = unavailable

    @on(Button.Pressed, "#validate-registration")
    @work
    async def validate(self) -> None:
        checklist = self.query_one(CheckList)
        if checklist.disabled or not checklist.selected:
            return
        checklist.disabled = True
        self.refresh_actions()
        result = self.query_one("#validation-result", Static)
        result.update(f"Validating with {self.backend_name}…")
        try:
            result.update(await self.validate_tasks(list(checklist.selected)))
        finally:
            checklist.disabled = False
            self.refresh_actions()

    @on(Button.Pressed, "#confirm-registration")
    def register(self) -> None:
        selected = self.query_one(CheckList).selected
        if selected:
            self.dismiss(list(selected))

    @on(Button.Pressed, "#cancel-registration")
    def action_cancel(self) -> None:
        self.dismiss()
