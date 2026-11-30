"""Project information and credits."""

from importlib.metadata import PackageNotFoundError, version

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static, TabPane


class AboutPage(TabPane):
    """Show the installed version, purpose, and license."""

    DEFAULT_CSS = """
    AboutPage .about-heading { text-style: bold; }
    AboutPage .about-version { color: $text-muted; margin-bottom: 1; }
    AboutPage .about-section { height: auto; margin-bottom: 1; }
    """

    def __init__(self) -> None:
        super().__init__("About", id="about_tab")

    def compose(self) -> ComposeResult:
        try:
            installed_version = version("endfield-helper")
        except PackageNotFoundError:
            installed_version = None

        with VerticalScroll(can_focus=False):
            yield Static("Endfield Helper", classes="about-heading")
            if installed_version is not None:
                yield Static(f"Version {installed_version}", classes="about-version")
            yield Static(
                "Claim daily Arknights: Endfield sign-in rewards with saved browser profiles "
                "and optional Windows schedules.",
                classes="about-section",
            )
            yield Static("Credits and license", classes="about-heading")
            yield Static(
                "Copyright © 2026 lđa. Project code is available under MIT or Apache 2.0. "
                "The Arknights: Endfield icon belongs to its respective rights holders.",
                classes="about-section",
            )
