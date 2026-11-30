"""Choose the linked tasks to submit for the selected schedule."""

from collections.abc import Awaitable, Callable
from typing import ClassVar

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, SelectionList, Static

from endfield_helper.schedules.submission import ScheduleWrite
from endfield_helper.ui.components.check_list import CheckList


class ScheduleSubmissionPrompt(ModalScreen[list[str]]):
    """Choose which linked tasks to validate, register, or update."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    CSS = """
    ScheduleSubmissionPrompt { align: center middle; }
    ScheduleSubmissionPrompt > VerticalScroll {
        width: 68; max-width: 100%; height: auto; max-height: 100%;
        padding: 1 2; background: $surface;
    }
    ScheduleSubmissionPrompt CheckList { height: auto; max-height: 10; margin: 1 0; }
    ScheduleSubmissionPrompt Horizontal { height: auto; }
    ScheduleSubmissionPrompt Button { width: 1fr; min-width: 8; }
    #validation-result { height: auto; }
    """

    def __init__(
        self,
        schedule_name: str,
        tasks: list[tuple[str, str]],
        backend_name: str,
        operation: ScheduleWrite,
        validate: Callable[[list[str]], Awaitable[str]],
    ) -> None:
        super().__init__()
        self.schedule_name = schedule_name
        self.tasks = tasks
        self.backend_name = backend_name
        self.operation = operation
        self.validate_tasks = validate

    def compose(self) -> ComposeResult:
        action = self.operation.capitalize()
        preposition = "in" if self.operation == "update" else "with"
        with VerticalScroll():
            yield Static(
                f"{action} {self.schedule_name} {preposition} {self.backend_name}",
                markup=False,
            )
            yield CheckList(
                *((Text(name), task_id, True) for task_id, name in self.tasks),
                id="register-tasks",
            )
            with Horizontal():
                yield Button("Validate", id="validate-registration")
                yield Button(action, variant="primary", id="confirm-submission")
                yield Button("Cancel", id="cancel-registration")
            yield Static("", id="validation-result", markup=False)

    @on(SelectionList.SelectedChanged, "#register-tasks")
    def selection_changed(self) -> None:
        self.query_one("#validation-result", Static).update("")
        self.refresh_actions(self.query_one(CheckList))

    def refresh_actions(self, checklist: CheckList) -> None:
        unavailable = checklist.disabled or not checklist.selected
        # Dismissing the modal can remove these buttons before its worker unwinds.
        for button in self.query("#validate-registration, #confirm-submission").results(
            Button
        ):
            button.disabled = unavailable

    @on(Button.Pressed, "#validate-registration")
    @work
    async def validate(self) -> None:
        checklist = self.query_one(CheckList)
        if checklist.disabled or not checklist.selected:
            return
        checklist.disabled = True
        self.refresh_actions(checklist)
        result = self.query_one("#validation-result", Static)
        result.update(f"Validating with {self.backend_name}…")
        try:
            result.update(await self.validate_tasks(list(checklist.selected)))
        finally:
            checklist.disabled = False
            self.refresh_actions(checklist)

    @on(Button.Pressed, "#confirm-submission")
    def confirm(self) -> None:
        selected = self.query_one(CheckList).selected
        if selected:
            self.dismiss(list(selected))

    @on(Button.Pressed, "#cancel-registration")
    def action_cancel(self) -> None:
        self.dismiss()
