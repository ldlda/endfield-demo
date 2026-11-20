"""About content for the setup workspace."""

from textual.app import ComposeResult
from textual.widgets import (
    Markdown,
    TabPane,
)


class AboutPage(TabPane):
    """Own the tool's introductory content."""

    def __init__(self):
        super().__init__("About", id="about_tab")

    def compose(self) -> ComposeResult:
        yield Markdown(
            "# Endfield Helper\n\nA setup tool for browser sign-in jobs."
            "\n\nThis workspace uses in-memory mock actions."
        )
