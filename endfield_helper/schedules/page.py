"""Select, inspect, and edit saved schedules."""

import asyncio
from pathlib import Path
from typing import Final

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.events import Resize
from textual.widgets import Button, Input, OptionList, Static, TabbedContent, TabPane
from textual.widgets.option_list import Option
from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.schedules.backend import scheduler_backend
from endfield_helper.schedules.duration import format_delay
from endfield_helper.schedules.editor import ScheduleEditor
from endfield_helper.schedules.model import Schedule
from endfield_helper.schedules.submission import (
    ScheduleSubmission,
    ScheduleWrite,
    submit_saved_schedule,
)
from endfield_helper.schedules.submission_prompt import ScheduleSubmissionPrompt


class SchedulePage(TabPane):
    """Edit the same config records used by workspace Save."""

    DEFAULT_CSS = """
    #schedule-workspace { height: 1fr; }
    #schedule-sidebar { width: 34; height: 1fr; margin-right: 2; }
    #add-schedule { margin-bottom: 1; }
    #schedule-list { width: 100%; height: 1fr; scrollbar-gutter: stable; }
    #schedule-details { width: 1fr; height: 1fr; }
    #schedule-details > ContentSwitcher > TabPane { padding: 0; }
    #schedule-overview { height: 1fr; }
    #schedule-title { text-style: bold; margin-bottom: 1; }
    #schedule-summary { margin-bottom: 1; }
    #scheduler-actions { height: auto; }
    #scheduler-actions Button { margin-right: 1; }
    #scheduler-status { height: auto; color: $text-muted; margin-top: 1; }
    SchedulePage.compact #schedule-workspace { layout: vertical; overflow-y: auto; }
    SchedulePage.compact #schedule-list { height: 5; }
    SchedulePage.stacked-actions #scheduler-actions { layout: vertical; }
    SchedulePage.compact #schedule-sidebar {
        width: 100%; height: auto; margin: 0 0 1 0;
    }
    SchedulePage.compact #schedule-details,
    SchedulePage.compact #schedule-overview { height: auto; }
    SchedulePage.compact.editing #schedule-sidebar { display: none; }
    SchedulePage.compact.editing #schedule-details { height: 1fr; }
    """

    def __init__(self, config: Config, *, config_path: Path | None = None) -> None:
        super().__init__("Schedule", id="schedule_tab")
        self.config: Final = config
        self.config_path: Final = config_path
        self.scheduler: Final = scheduler_backend()
        self.selected_schedule_id = config.schedules[0].id if config.schedules else None
        self._editor_finished = True
        self._scheduler_status: dict[str, str] = {}
        self._checking: set[str] = set()
        self._submitting: set[str] = set()

    def compose(self) -> ComposeResult:
        with Horizontal(id="schedule-workspace"):
            with VerticalScroll(id="schedule-sidebar", can_focus=False):
                yield Button("Add schedule", variant="primary", id="add-schedule")
                yield OptionList(id="schedule-list")
            with TabbedContent(id="schedule-details", initial="schedule-overview-pane"):
                with (
                    TabPane("Overview", id="schedule-overview-pane"),
                    VerticalScroll(id="schedule-overview", can_focus=False),
                ):
                    yield Static("", id="schedule-title", markup=False)
                    yield Static("", id="schedule-summary", markup=False)
                    backend_name = self.scheduler.name if self.scheduler else ""
                    with Horizontal(id="scheduler-actions"):
                        yield Button(
                            f"Register with {backend_name}…", id="register-schedule"
                        )
                        yield Button(f"Update in {backend_name}…", id="update-schedule")
                    yield Button(f"Check {backend_name} status", id="check-schedule")
                    yield Static("", id="scheduler-status", markup=False)
                yield TabPane("Edit", id="schedule-edit-pane")

    def on_mount(self) -> None:
        self.apply_width(self.app.size.width)
        self.refresh_schedules()

    def on_resize(self, event: Resize) -> None:
        self.apply_width(event.size.width)

    def apply_width(self, width: int) -> None:
        compact = width < 78
        # The sidebar takes horizontal space only in the non-compact layout.
        overview_width = width if compact else width - 36
        self.set_class(compact, "compact")
        self.set_class(overview_width < 60, "stacked-actions")

    def on_show(self) -> None:
        if self.is_mounted:
            self.show_schedule()

    def selected_schedule(self) -> Schedule | None:
        return next(
            (
                item
                for item in self.config.schedules
                if item.id == self.selected_schedule_id
            ),
            None,
        )

    def refresh_schedules(self) -> None:
        picker = self.query_one("#schedule-list", OptionList)
        picker.clear_options()
        picker.add_options(
            Option(Text(item.name), id=item.id) for item in self.config.schedules
        )
        picker.highlighted = next(
            (
                index
                for index, item in enumerate(self.config.schedules)
                if item.id == self.selected_schedule_id
            ),
            None,
        )
        self.show_schedule()

    def show_schedule(self) -> None:
        schedule = self.selected_schedule()
        tabs = self.query_one("#schedule-details", TabbedContent)
        button = self.query_one("#check-schedule", Button)
        register = self.query_one("#register-schedule", Button)
        update = self.query_one("#update-schedule", Button)
        update.display = register.display = (
            self.scheduler is not None
            and self.config_path is not None
            and schedule is not None
            and bool(schedule.task_ids)
        )
        if schedule is None:
            title = "No schedules yet"
            summary = "Choose Add schedule to set a daily time."
            message = ""
            button.display = False
            if tabs.active != "schedule-edit-pane":
                tabs.disable_tab("schedule-edit-pane")
        else:
            title = schedule.name
            task_names = {task.id: task.name for task in self.config.tasks}
            names = (
                ", ".join(
                    task_names.get(task_id, task_id) for task_id in schedule.task_ids
                )
                or "None selected"
            )
            catch_up = "On" if schedule.catch_up else "Off"
            retry = schedule.retry
            retry_summary = (
                f"{retry.count} {'retry' if retry.count == 1 else 'retries'}, "
                f"{format_delay(retry.delay_seconds)} apart"
                if retry
                else "No retries"
            )
            summary = (
                f"Daily at {schedule.timing.at.isoformat()} (local time)\n"
                f"Tasks: {names}\n"
                f"Run after a missed scheduled start: {catch_up}\n{retry_summary}"
            )
            message = self._scheduler_status.get(schedule.id, "")
            tabs.enable_tab("schedule-edit-pane")
            button.display = (
                self.scheduler is not None
                and self.config_path is not None
                and len(schedule.task_ids) == 1
            )
            busy = schedule.id in self._checking or schedule.id in self._submitting
            button.disabled = register.disabled = update.disabled = busy
        self.query_one("#schedule-title", Static).update(title)
        self.query_one("#schedule-summary", Static).update(summary)
        self.query_one("#scheduler-status", Static).update(
            message if button.display or register.display else ""
        )

    @on(Button.Pressed, "#register-schedule")
    @on(Button.Pressed, "#update-schedule")
    def request_submission(self, event: Button.Pressed) -> None:
        event.stop()
        schedule = self.selected_schedule()
        if (
            self.scheduler is None
            or schedule is None
            or not schedule.task_ids
            or schedule.id in self._submitting
        ):
            return
        names = {task.id: task.name for task in self.config.tasks}
        operation: ScheduleWrite = (
            "update" if event.button.id == "update-schedule" else "register"
        )

        def submit_selected(chosen: list[str] | None) -> None:
            if chosen:
                self.submit_schedule(schedule, chosen, operation)

        self.app.push_screen(
            ScheduleSubmissionPrompt(
                schedule.name,
                [(task_id, names[task_id]) for task_id in schedule.task_ids],
                self.scheduler.name,
                operation,
                lambda chosen: self.submit_saved(schedule, chosen, "validate"),
            ),
            submit_selected,
        )

    @work
    async def submit_schedule(
        self, schedule: Schedule, chosen: list[str], operation: ScheduleWrite
    ) -> None:
        if self.scheduler is None or schedule.id in self._submitting:
            return
        self._submitting.add(schedule.id)
        action = "Updating in" if operation == "update" else "Registering with"
        self._scheduler_status[schedule.id] = f"{action} {self.scheduler.name}…"
        self.show_schedule()
        try:
            message = await self.submit_saved(schedule, chosen, operation)
        finally:
            self._submitting.discard(schedule.id)
        if any(item is schedule for item in self.config.schedules):
            self._scheduler_status[schedule.id] = message
        else:
            self._scheduler_status.pop(schedule.id, None)
        self.show_schedule()

    async def submit_saved(
        self, schedule: Schedule, chosen: list[str], operation: ScheduleSubmission
    ) -> str:
        """Run the scheduler off the UI thread and summarize each result."""
        path, scheduler = self.config_path, self.scheduler
        if path is None or scheduler is None:
            return "A saved schedule and a supported scheduler are required."
        try:
            results = await asyncio.to_thread(
                submit_saved_schedule, scheduler, path, schedule, chosen, operation
            )
        except (OSError, ValueError, TOMLKitError) as error:
            return str(error)
        if operation == "validate":
            return "\n".join(
                f"{result.task_id}: {result.error or f'Validated by {scheduler.name}'}"
                for result in results
            )
        action = "Updated" if operation == "update" else "Registered"
        return "\n".join(
            f"{result.task_id}: {result.error or f'{action} at {result.path}'}"
            for result in results
        )

    @on(OptionList.OptionHighlighted, "#schedule-list")
    async def select_schedule(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        if (
            event.option_index != event.option_list.highlighted
            or event.option.id == self.selected_schedule_id
        ):
            return
        self.selected_schedule_id = event.option.id
        self.show_schedule()
        if (
            self.query_one("#schedule-details", TabbedContent).active
            == "schedule-edit-pane"
        ):
            await self.mount_editor(self.selected_schedule())

    async def mount_editor(self, schedule: Schedule | None) -> None:
        pane = self.query_one("#schedule-edit-pane", TabPane)
        async with self.batch():
            await pane.remove_children()
            await pane.mount(
                ScheduleEditor(schedule, self.config.tasks, self.finish_editor)
            )
        self._editor_finished = False

    @on(Button.Pressed, "#add-schedule")
    async def add_schedule(self, event: Button.Pressed) -> None:
        event.stop()
        await self.mount_editor(None)
        tabs = self.query_one("#schedule-details", TabbedContent)
        tabs.enable_tab("schedule-edit-pane")
        tabs.active = "schedule-edit-pane"
        self.query_one("#schedule-name", Input).focus()

    @on(TabbedContent.TabActivated, "#schedule-details")
    async def open_edit_tab(self, event: TabbedContent.TabActivated) -> None:
        if event.pane.id != event.tabbed_content.active:
            return
        editing = event.pane.id == "schedule-edit-pane"
        self.set_class(editing, "editing")
        if not editing:
            return
        editor = event.pane.query_one(ScheduleEditor) if event.pane.children else None
        if (
            self._editor_finished
            or editor is None
            or (
                editor.schedule is not None
                and editor.schedule.id != self.selected_schedule_id
            )
        ):
            await self.mount_editor(self.selected_schedule())
        event.pane.query_one("#schedule-name", Input).focus()

    def finish_editor(self, updated: Schedule | None) -> None:
        self._editor_finished = True
        if updated is not None:
            original = self.query_one(ScheduleEditor).schedule
            for index, schedule in enumerate(self.config.schedules):
                if schedule.id == updated.id:
                    if original is not None and schedule is not original:
                        # Preserve memberships changed from Tasks while this
                        # form was open. Apply only this form's checkbox edits.
                        removed = set(original.task_ids) - set(updated.task_ids)
                        kept = [
                            task_id
                            for task_id in schedule.task_ids
                            if task_id not in removed
                        ]
                        added = [
                            task_id
                            for task_id in updated.task_ids
                            if task_id not in original.task_ids and task_id not in kept
                        ]
                        updated = updated.model_copy(update={"task_ids": kept + added})
                    self.config.schedules[index] = updated
                    break
            else:
                self.config.schedules.append(updated)
            self.selected_schedule_id = updated.id
            self._scheduler_status.pop(updated.id, None)
        # Focus the sidebar before switching so the old form cannot reopen Edit.
        self.remove_class("editing")
        self.query_one("#add-schedule", Button).focus()
        self.query_one(
            "#schedule-details", TabbedContent
        ).active = "schedule-overview-pane"
        self.refresh_schedules()

    @on(Button.Pressed, "#check-schedule")
    def request_scheduler_status(self, event: Button.Pressed) -> None:
        event.stop()
        schedule = self.selected_schedule()
        if schedule is not None and schedule.id not in self._checking:
            self.check_status(schedule)

    @work
    async def check_status(self, schedule: Schedule) -> None:
        """Keep a lookup result attached to the schedule that requested it."""
        if self.config_path is None or self.scheduler is None:
            return
        self._checking.add(schedule.id)
        self._scheduler_status[schedule.id] = f"Checking {self.scheduler.name} status…"
        self.show_schedule()
        try:
            task = await asyncio.to_thread(
                self.scheduler.query_schedule, self.config_path, schedule
            )
            message = f"{self.scheduler.name}: {task.state}"
            if task.next_run is not None:
                message += f" · Next run: {task.next_run:%Y-%m-%d %H:%M:%S}"
            if task.last_run is not None:
                message += f"\nLast run: {task.last_run:%Y-%m-%d %H:%M:%S} · Result: 0x{task.last_result & 0xFFFFFFFF:08X}"
        except (OSError, ValueError) as error:
            message = str(error)
        finally:
            self._checking.discard(schedule.id)
        if any(item is schedule for item in self.config.schedules):
            self._scheduler_status[schedule.id] = message
        self.show_schedule()
