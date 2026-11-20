"""Workspace information refreshed when the tab becomes visible."""

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import (
    Static,
    TabPane,
)

from endfield_helper.config import Config


class InfoPage(TabPane):
    """Display configuration without depending on the task page."""

    def __init__(self, config: Config):
        super().__init__("Info", id="info_tab")
        self.config = config

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(
                f"{len(self.config.profiles)} profiles · {len(self.config.tasks)} tasks · "
                f"{len(self.config.schedules)} configured schedules",
                markup=False,
                id="workspace-summary",
            )
            for profile in self.config.profiles:
                yield Static(
                    f"\n{profile.name} · ID: {profile.id}\n"
                    f"Data directory: {profile.data_dir}\nChrome profile: {profile.directory}",
                    markup=False,
                )

    def on_show(self) -> None:
        """Task actions mutate the shared config list while this tab is hidden."""
        if self.is_mounted:
            self.query_one("#workspace-summary", Static).update(
                f"{len(self.config.profiles)} profiles · {len(self.config.tasks)} tasks · "
                f"{len(self.config.schedules)} configured schedules"
            )
