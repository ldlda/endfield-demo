"""Profile settings form; saving metadata never changes browser files."""

from collections.abc import Callable
from pathlib import Path
from stat import S_ISDIR
from typing import ClassVar, Final
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Label, Static

from endfield_helper.app.model import AppModel
from endfield_helper.profiles.directory_picker import ChromeProfilePicker
from endfield_helper.profiles.model import Profile
from endfield_helper.ui.components.directory_picker import DirectoryPicker


class ProfileEditor(VerticalScroll):
    """Create or replace profile settings while preserving an existing ID."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    ProfileEditor { height: 1fr; }
    #profile-form-title { text-style: bold; margin-bottom: 1; }
    ProfileEditor Input { margin-bottom: 1; }
    ProfileEditor .profile-path-row { height: auto; }
    ProfileEditor .profile-path-row Input { width: 1fr; }
    ProfileEditor .profile-browse { width: 5; min-width: 5; margin-left: 1; }
    #profile-storage-note { height: auto; color: $text-muted; margin-bottom: 1; }
    #profile-form-error { height: auto; color: $error; }
    #profile-form-actions { height: auto; }
    #profile-form-actions Button { width: 1fr; margin-right: 1; }
    """

    def __init__(
        self,
        model: AppModel,
        on_finish: Callable[[Profile | None, Profile | None], None],
    ) -> None:
        super().__init__(can_focus=False)
        self.model: Final = model
        self.on_finish: Final = on_finish
        self.editing_profile: Profile | None = None

    def compose(self) -> ComposeResult:
        yield Static("Edit profile", id="profile-form-title")
        yield Label("Name")
        yield Input(id="profile-name")
        yield Label("Browser data directory")
        with Horizontal(classes="profile-path-row"):
            yield Input(
                placeholder="e.g. browser-data/main",
                id="profile-data-dir",
            )
            yield Button(
                "📁",
                id="browse-data-dir",
                classes="profile-browse",
                tooltip="Browse browser data directories",
            )
        yield Label("Chrome profile directory")
        with Horizontal(classes="profile-path-row"):
            yield Input(id="profile-directory")
            yield Button(
                "📁",
                id="browse-profile-dir",
                classes="profile-browse",
                tooltip="Choose an existing Chrome profile",
            )
        yield Static(
            "Changing the browser path selects different login data.",
            id="profile-storage-note",
            markup=False,
        )
        yield Static("", id="profile-form-error", markup=False)
        with Horizontal(id="profile-form-actions"):
            yield Button("Cancel", id="cancel-profile")
            yield Button("Apply", variant="primary", id="save-profile")

    def load_profile(self, profile: Profile | None) -> None:
        """Load the current record, or reset the form for a new profile."""
        self.editing_profile = profile
        self.query_one("#profile-form-title", Static).update(
            "Edit profile" if profile is not None else "Add profile"
        )
        self.query_one("#profile-name", Input).value = profile.name if profile else ""
        self.query_one("#profile-data-dir", Input).value = (
            str(profile.data_dir) if profile else ""
        )
        self.query_one("#profile-directory", Input).value = (
            profile.directory if profile else "Default"
        )
        self.show_storage_note(str(profile.data_dir) if profile else "")
        self.query_one("#profile-form-error", Static).update("")

    @on(Input.Changed, "#profile-data-dir")
    def data_directory_changed(self, event: Input.Changed) -> None:
        self.show_storage_note(event.value)

    def show_storage_note(self, value: str) -> None:
        """Explain a new directory without creating it during profile editing."""
        note = self.query_one("#profile-storage-note", Static)
        path = value.strip()
        message = ""
        if path:
            try:
                is_directory = S_ISDIR(Path(path).stat().st_mode)
            except FileNotFoundError:
                message = "This directory doesn’t exist yet. Log in will create it."
            except OSError, ValueError:
                message = "This path can’t be opened as a browser data directory."
            else:
                if not is_directory:
                    message = "This path is a file. Choose a directory."
                elif self.editing_profile is not None:
                    message = "Changing the browser path selects different login data."
        note.update(message)
        note.display = bool(message)

    def action_cancel(self) -> None:
        self.on_finish(None, self.editing_profile)

    @on(Button.Pressed, "#browse-data-dir")
    def browse_data_directory(self, event: Button.Pressed) -> None:
        event.stop()
        field = self.query_one("#profile-data-dir", Input)
        try:
            start = Path(field.value.strip()).expanduser().resolve()
        except (OSError, RuntimeError, ValueError) as error:
            self.query_one("#profile-form-error", Static).update(str(error))
            return
        while not start.is_dir() and start.parent != start:
            start = start.parent
        if not start.is_dir():
            start = Path.cwd()

        def selected(path: Path | None) -> None:
            if path is not None:
                field.value = str(path)

        self.app.push_screen(DirectoryPicker(start), selected)

    @on(Button.Pressed, "#browse-profile-dir")
    def browse_chrome_profiles(self, event: Button.Pressed) -> None:
        event.stop()
        error = self.query_one("#profile-form-error", Static)
        root_value = self.query_one("#profile-data-dir", Input).value.strip()
        if not root_value:
            error.update("Choose a browser data directory first.")
            return
        try:
            root = Path(root_value).expanduser().resolve()
            # Chromium's data root also contains cache and service directories.
            directories = sorted(
                (
                    path.name
                    for path in root.iterdir()
                    if path.is_dir()
                    and (
                        path.name == "Default"
                        or path.name.startswith("Profile ")
                        or (path / "Preferences").is_file()
                    )
                ),
                key=str.casefold,
            )
        except (OSError, RuntimeError, ValueError) as exc:
            error.update(str(exc))
            return
        if not directories:
            error.update(
                "No Chrome profile folders found. You can enter a name manually."
            )
            return
        error.update("")

        def selected(name: str | None) -> None:
            if name is not None:
                self.query_one("#profile-directory", Input).value = name

        self.app.push_screen(ChromeProfilePicker(root, directories), selected)

    @on(Button.Pressed, "#cancel-profile")
    def cancel(self, event: Button.Pressed) -> None:
        event.stop()
        self.action_cancel()

    @on(Button.Pressed, "#save-profile")
    def save(self, event: Button.Pressed) -> None:
        event.stop()
        values = {
            selector: self.query_one(selector, Input).value.strip()
            for selector in ("#profile-name", "#profile-data-dir", "#profile-directory")
        }
        error = self.query_one("#profile-form-error", Static)
        for selector, message in (
            ("#profile-name", "Enter a profile name."),
            ("#profile-data-dir", "Choose a browser data directory."),
            ("#profile-directory", "Choose a Chrome profile directory."),
        ):
            if not values[selector]:
                error.update(message)
                self.query_one(selector, Input).focus()
                return
        try:
            profile = Profile(
                id=self.editing_profile.id
                if self.editing_profile
                else f"profile-{uuid4().hex}",
                name=values["#profile-name"],
                data_dir=Path(values["#profile-data-dir"]),
                directory=values["#profile-directory"],
            )
            if self.editing_profile is None:
                self.model.create_profile(profile)
            else:
                self.model.update_profile(profile)
        except ValueError as exc:
            error.update(str(exc))
            return
        self.on_finish(profile, self.editing_profile)
