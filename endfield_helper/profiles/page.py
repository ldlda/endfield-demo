"""Saved browser identities and their in-memory editing flow."""

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.events import Resize
from textual.message import Message
from textual.widgets import Button, Input, OptionList, Static, TabbedContent, TabPane
from textual.widgets.option_list import Option

from endfield_helper.app.model import AppModel
from endfield_helper.profiles.editor import ProfileEditor
from endfield_helper.profiles.model import Profile
from endfield_helper.ui.components.action_row import ActionRow


class ProfilesPage(TabPane):
    """Select saved identities and edit them through model actions."""

    DEFAULT_CSS = """
    #profile-toolbar { height: auto; margin-bottom: 1; }
    #profile-toolbar Button { margin-right: 1; }
    #profile-workspace { height: 1fr; }
    #profile-sidebar { width: 34; height: 1fr; margin-right: 2; }
    #profile-list { width: 100%; height: 1fr; }
    #profile-details { width: 1fr; height: 1fr; }
    #profile-details > ContentSwitcher > TabPane { padding: 0; }
    #profile-overview { height: 1fr; }
    #profile-title { text-style: bold; margin-bottom: 1; }
    #profile-settings, #profile-usage { height: auto; margin-bottom: 1; }
    #profile-status { height: auto; color: $text-muted; }
    OptionList { scrollbar-gutter: stable; }
    ProfilesPage.compact #profile-workspace { layout: vertical; overflow-y: auto; }
    ProfilesPage.compact #profile-details,
    ProfilesPage.compact #profile-overview,
    ProfilesPage.compact ProfileEditor { height: auto; }
    ProfilesPage.compact #profile-sidebar {
        width: 100%; height: auto; margin: 0 0 1 0;
    }
    ProfilesPage.compact #profile-list { height: 5; }
    """

    class CreateTask(Message):
        """Request a task for the selected profile."""

        def __init__(self, profile_id: str) -> None:
            super().__init__()
            self.profile_id = profile_id

    class Changed(Message):
        """Tell the shell which task results may now describe an old identity."""

        def __init__(self, profile_id: str, storage_changed: bool) -> None:
            super().__init__()
            self.profile_id = profile_id
            self.storage_changed = storage_changed

    def __init__(self, model: AppModel) -> None:
        super().__init__("Profiles", id="profiles_tab")
        self.model = model
        self.selected_profile_id: str | None = next(iter(model.profiles), None)
        self._adding_profile = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="profile-workspace"):
            with VerticalScroll(id="profile-sidebar", can_focus=False):
                with ActionRow(id="profile-toolbar"):
                    yield Button("Add profile", variant="primary", id="add-profile")
                yield OptionList(id="profile-list")
            with TabbedContent(id="profile-details", initial="profile-overview-pane"):
                with (
                    TabPane("Overview", id="profile-overview-pane"),
                    VerticalScroll(id="profile-overview", can_focus=False),
                ):
                    yield Static(id="profile-title", markup=False)
                    yield Static(id="profile-settings", markup=False)
                    yield Static(id="profile-usage", markup=False)
                    yield Button(
                        "Create task for this profile", id="profile-create-task"
                    )
                    yield Static("", id="profile-status", markup=False)
                with TabPane("Edit", id="profile-edit-pane"):
                    yield ProfileEditor(self.model, self.finish_editor)

    def on_mount(self) -> None:
        self.set_class(self.app.size.width < 78, "compact")
        self.refresh_profiles()

    def on_show(self) -> None:
        if self.is_mounted:
            self.refresh_profiles()

    def on_resize(self, event: Resize) -> None:
        self.set_class(event.size.width < 78, "compact")

    def refresh_profiles(self) -> None:
        """Refresh names and task usage without deriving identity from a label."""
        if self.selected_profile_id not in self.model.profiles:
            self.selected_profile_id = next(iter(self.model.profiles), None)
        options = self.query_one("#profile-list", OptionList)
        options.clear_options()
        options.add_options(
            Option(Text(profile.name), id=profile.id)
            for profile in self.model.profiles.values()
        )
        if self.selected_profile_id is not None:
            options.highlighted = list(self.model.profiles).index(
                self.selected_profile_id
            )
        self.show_profile()

    def show_profile(self) -> None:
        profile_id = self.selected_profile_id
        profile = (
            self.model.profiles.get(profile_id) if profile_id is not None else None
        )
        if profile is None:
            title = "No profiles yet"
            settings = "Choose Add profile to describe an account's browser identity."
            usage = ""
        else:
            title = profile.name
            settings = f"Data directory: {profile.data_dir}\nChrome profile: {profile.directory}"
            tasks = [
                task.name
                for task in self.model.tasks.values()
                if task.profile_id == profile.id
            ]
            usage = (
                "Used by: " + ", ".join(tasks)
                if tasks
                else "Not used by any tasks yet."
            )
        self.query_one("#profile-title", Static).update(title)
        self.query_one("#profile-settings", Static).update(settings)
        self.query_one("#profile-usage", Static).update(usage)
        tabs = self.query_one("#profile-details", TabbedContent)
        if profile is None and not self._adding_profile:
            tabs.disable_tab("profile-edit-pane")
        else:
            tabs.enable_tab("profile-edit-pane")
        self.query_one("#profile-create-task", Button).display = profile is not None

    @on(Button.Pressed, "#profile-create-task")
    def create_task(self, event: Button.Pressed) -> None:
        event.stop()
        if self.selected_profile_id is not None:
            self.post_message(self.CreateTask(self.selected_profile_id))

    @on(OptionList.OptionHighlighted, "#profile-list")
    def select_profile(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        # Ignore obsolete highlights from rebuilding the list after an edit.
        if (
            event.option_index != event.option_list.highlighted
            or event.option.id == self.selected_profile_id
        ):
            return
        self.selected_profile_id = event.option.id
        self.show_profile()
        if (
            self.query_one("#profile-details", TabbedContent).active
            == "profile-edit-pane"
        ):
            self._adding_profile = False
            self.load_selected_profile()

    def profile_saved(
        self, profile: Profile | None, *, previous: Profile | None
    ) -> None:
        if profile is None:
            return
        storage_changed = previous is not None and (
            previous.data_dir != profile.data_dir
            or previous.directory != profile.directory
        )
        self.selected_profile_id = profile.id
        self.refresh_profiles()
        self.query_one("#profile-status", Static).update("Profile updated.")
        self.post_message(self.Changed(profile.id, storage_changed))

    def load_selected_profile(self) -> None:
        profile_id = self.selected_profile_id
        profile = (
            self.model.profiles.get(profile_id) if profile_id is not None else None
        )
        self.query_one(ProfileEditor).load_profile(profile)

    @on(Button.Pressed, "#add-profile")
    def add_profile(self, event: Button.Pressed) -> None:
        event.stop()
        self._adding_profile = True
        self.query_one(ProfileEditor).load_profile(None)
        tabs = self.query_one("#profile-details", TabbedContent)
        tabs.enable_tab("profile-edit-pane")
        tabs.active = "profile-edit-pane"
        self.query_one("#profile-name", Input).focus()

    @on(TabbedContent.TabActivated, "#profile-details")
    def open_edit_tab(self, event: TabbedContent.TabActivated) -> None:
        if (
            event.pane.id != "profile-edit-pane"
            or event.tabbed_content.active != event.pane.id
        ):
            return
        if not self._adding_profile:
            self.load_selected_profile()
        self.query_one("#profile-name", Input).focus()

    def finish_editor(self, profile: Profile | None, previous: Profile | None) -> None:
        self._adding_profile = False
        # Move focus out before switching panes. A focused child activates its tab.
        self.query_one("#add-profile", Button).focus()
        self.query_one(
            "#profile-details", TabbedContent
        ).active = "profile-overview-pane"
        self.profile_saved(profile, previous=previous)
        if profile is None:
            self.show_profile()
