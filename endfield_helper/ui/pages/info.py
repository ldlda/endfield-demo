"""Workspace dashboard with the active configuration and record counts."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Final

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Button, Static, TabPane

from endfield_helper.config import Config


class InfoPage(TabPane):
    """Summarize the current workspace and where its edits can be saved."""

    DEFAULT_CSS = """
    InfoPage .info-heading { text-style: bold; }
    InfoPage .info-section { height: auto; margin-bottom: 1; }
    InfoPage #config-location { color: $text-muted; }
    """

    def __init__(self, config: Config, *, config_path: Path | None = None) -> None:
        super().__init__("Info", id="info_tab")
        self.config: Final = config
        self.config_path: Final = config_path

    def compose(self) -> ComposeResult:
        with VerticalScroll(can_focus=False):
            if self.config_path is None:
                yield Static("Configuration", classes="info-heading")
            else:
                yield Button(
                    "Open configuration",
                    id="open-config",
                    tooltip="Open the active TOML file in its associated app",
                )
            yield Static(
                str(self.config_path)
                if self.config_path is not None
                else "In-memory workspace",
                id="config-location",
                classes="info-section",
                markup=False,
            )
            yield Static("Workspace", classes="info-heading")
            yield Static("", classes="info-section", id="workspace-summary")
            yield Static("Schedule coverage", classes="info-heading")
            yield Static("", classes="info-section", id="schedule-coverage")

    @on(Button.Pressed, "#open-config")
    def open_config(self) -> None:
        """Open the same file that workspace Save writes to."""
        path = self.config_path
        if path is None:
            return
        try:
            if not path.is_file():
                raise FileNotFoundError(f"Configuration file is missing: {path}")
            if sys.platform == "win32":
                os.startfile(path)
            else:
                subprocess.Popen(
                    ["open" if sys.platform == "darwin" else "xdg-open", str(path)]
                )
        except OSError as error:
            self.notify(
                str(error), title="Could not open configuration", severity="error"
            )

    def refresh_summary(self) -> None:
        """Read current settings each time Info becomes visible."""
        config = self.config
        self.query_one("#workspace-summary", Static).update(
            f"Profiles {len(config.profiles)} · Tasks {len(config.tasks)} · "
            f"Schedules {len(config.schedules)}"
        )
        scheduled_tasks = {
            task_id for schedule in config.schedules for task_id in schedule.task_ids
        }
        manual_tasks = sum(task.id not in scheduled_tasks for task in config.tasks)
        self.query_one("#schedule-coverage", Static).update(
            f"In a schedule {len(scheduled_tasks)} · Manual only {manual_tasks}"
        )

    def on_mount(self) -> None:
        self.refresh_summary()

    def on_show(self) -> None:
        if self.is_mounted:
            self.refresh_summary()
