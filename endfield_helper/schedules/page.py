"""Inspect and edit configured schedules."""

import asyncio
import sys
from pathlib import Path

from textual import on, work
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.widgets import (
    Button,
    Label,
    Static,
    TabPane,
)

from endfield_helper.config import Config
from endfield_helper.schedules.editor import ScheduleEditor
from endfield_helper.schedules.model import Schedule
from endfield_helper.schedules.windows import query_schedule


class SchedulePage(TabPane):
    """Apply schedule edits to the same config used by workspace Save."""

    DEFAULT_CSS = """
    SchedulePage .schedule-card {
        height: auto; margin-bottom: 1; padding: 0 1 1 1;
        border: round $border;
    }
    SchedulePage .schedule-title { text-style: bold; }
    SchedulePage .schedule-summary { margin-bottom: 1; }
    SchedulePage .schedule-actions { height: auto; }
    SchedulePage .schedule-actions Button { margin-bottom: 1; }
    SchedulePage .windows-status { height: auto; color: $text-muted; }
    """

    def __init__(self, config: Config, *, config_path: Path | None = None) -> None:
        super().__init__("Schedule", id="schedule_tab")
        self.config = config
        self.config_path = config_path

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            if not self.config.schedules:
                yield Label("No schedules configured. Tasks can still be run manually.")
            task_names = {task.id: task.name for task in self.config.tasks}
            for index, schedule in enumerate(self.config.schedules):
                retry = (
                    f"{schedule.retry.count} retries, {schedule.retry.delay_seconds}s apart"
                    if schedule.retry is not None
                    else "No retries"
                )
                catch_up = (
                    "Run once after a missed start"
                    if schedule.catch_up
                    else "Skip missed starts"
                )
                names = ", ".join(
                    task_names.get(task_id, task_id) for task_id in schedule.task_ids
                )
                with Vertical(classes="schedule-card"):
                    yield Static(schedule.name, classes="schedule-title", markup=False)
                    yield Static(
                        f"Daily at {schedule.timing.at.isoformat()} (local time)\n"
                        f"Tasks: {names}\n"
                        f"{catch_up} · {retry}",
                        classes="schedule-summary",
                        markup=False,
                    )
                    with Vertical(classes="schedule-actions"):
                        yield Button(
                            "Edit schedule",
                            id=f"edit-schedule-{index}",
                            classes="edit-schedule",
                        )
                        if (
                            sys.platform == "win32"
                            and self.config_path is not None
                            and len(schedule.task_ids) == 1
                        ):
                            yield Button(
                                "Check Windows status",
                                id=f"check-schedule-{index}",
                                classes="check-schedule",
                            )
                    yield Static(
                        "",
                        id=f"windows-status-{index}",
                        classes="windows-status",
                        markup=False,
                    )

    @on(Button.Pressed, ".edit-schedule")
    def edit_schedule(self, event: Button.Pressed) -> None:
        event.stop()
        button_id = event.button.id or ""
        index = int(button_id.removeprefix("edit-schedule-"))
        schedule = self.config.schedules[index]

        async def apply(updated: Schedule | None) -> None:
            if updated is not None:
                self.config.schedules[index] = updated
                await self.recompose()

        self.app.push_screen(ScheduleEditor(schedule, self.config.tasks), apply)

    @on(Button.Pressed, ".check-schedule")
    def request_windows_status(self, event: Button.Pressed) -> None:
        event.stop()
        index = int((event.button.id or "").removeprefix("check-schedule-"))
        self.check_windows(index, event.button)

    @work
    async def check_windows(self, index: int, button: Button) -> None:
        """Read the live task without blocking the Textual event loop."""
        if self.config_path is None:
            return
        status = self.query_one(f"#windows-status-{index}", Static)
        button.disabled = True
        status.update("Checking Windows Task Scheduler…")
        try:
            task = await asyncio.to_thread(
                query_schedule, self.config_path, self.config.schedules[index]
            )
            message = f"Windows: {task.state}"
            if task.next_run is not None:
                message += f" · Next run: {task.next_run:%Y-%m-%d %H:%M:%S}"
            if task.last_run is not None:
                message += f"\nLast run: {task.last_run:%Y-%m-%d %H:%M:%S} · Result: 0x{task.last_result & 0xFFFFFFFF:08X}"
            status.update(message)
        except (OSError, ValueError) as error:
            status.update(str(error))
        finally:
            button.disabled = False
