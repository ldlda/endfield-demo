"""Preferences for the current Textual workspace session."""

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import (
    Label,
    Switch,
    TabPane,
)


class SettingsPage(TabPane):
    """Expose workspace UI preferences."""

    DEFAULT_CSS = "SettingsPage Horizontal { height: auto; align-vertical: middle; }"

    def __init__(self):
        super().__init__("Settings", id="settings_tab")

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Switch(True, id="confirm-save")
            yield Label("Confirm Ctrl+S saves for this session")
