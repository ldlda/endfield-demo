"""Workspace information refreshed when the tab becomes visible."""

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import (
    Static,
    TabPane,
)

from endfield_helper.config import Config


class InfoPage(TabPane):
    """Display configuration without depending on the task page."""

    DEFAULT_CSS = "#profile-information { height: auto; }"

    def __init__(self, config: Config, *, config_path: Path | None = None) -> None:
        super().__init__("Info", id="info_tab")
        self.config = config
        self.config_path = config_path

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(
                f"Config file: {self.config_path}"
                if self.config_path is not None
                else "Config: In-memory workspace",
                markup=False,
            )
            yield Static("", markup=False, id="workspace-summary")
            yield Container(id="profile-information")

    async def refresh_profiles(self) -> None:
        """Read current records instead of keeping labels from initial compose."""
        self.query_one("#workspace-summary", Static).update(
            f"{len(self.config.profiles)} profiles · {len(self.config.tasks)} tasks · "
            f"{len(self.config.schedules)} configured schedules"
        )
        information = self.query_one("#profile-information", Container)
        await information.remove_children()
        if self.config.profiles:
            await information.mount(
                *(
                    Static(
                        f"\n{profile.name} · ID: {profile.id}\n"
                        f"Data directory: {profile.data_dir}\nChrome profile: {profile.directory}",
                        markup=False,
                    )
                    for profile in self.config.profiles
                )
            )

    async def on_mount(self) -> None:
        await self.refresh_profiles()

    async def on_show(self) -> None:
        if self.is_mounted:
            await self.refresh_profiles()
