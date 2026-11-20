"""Placeholder for configuration settings."""

from textual.app import ComposeResult
from textual.widgets import (
    Label,
    TabPane,
)


class SettingsPage(TabPane):
    """Placeholder for configuration editing."""

    def __init__(self):
        super().__init__("Settings", id="settings_tab")

    def compose(self) -> ComposeResult:
        yield Label("Configuration editing will come after the task flow.")
