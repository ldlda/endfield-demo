"""Scenario controls available only for mock automation implementations."""

from collections.abc import Callable

from textual import on
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Label, Select

from endfield_helper.automations.mock import MockAutomation, MockScenario
from endfield_helper.automations.model import Automation


class MockControls(Vertical):
    """Own the scenario dropdown, without putting mock behavior in the task page."""

    DEFAULT_CSS = """
    MockControls { height: auto; }
    #scenario { width: 1fr; margin-bottom: 1; }
    """

    def __init__(
        self,
        automation: MockAutomation,
        on_change: Callable[[], None],
    ) -> None:
        super().__init__()
        self.automation = automation
        self.on_change = on_change

    def compose(self) -> ComposeResult:
        yield Label("Mock controls · no browser will open")
        yield Select(
            [
                ("Login required", MockScenario.LOGIN_REQUIRED),
                ("Successful claim", MockScenario.SUCCESS),
                ("Already claimed", MockScenario.ALREADY_CLAIMED),
                ("Connection failure", MockScenario.CONNECTION_ERROR),
            ],
            value=self.automation.scenario,
            allow_blank=False,
            id="scenario",
        )

    @on(Select.Changed, "#scenario")
    def change_scenario(self, event: Select.Changed) -> None:
        event.stop()
        scenario = event.value
        # Select emits its initial value on mount. Switching tasks must not reset
        # the automation's login/claim state merely by displaying its controls.
        if (
            not isinstance(scenario, MockScenario)
            or scenario == self.automation.scenario
        ):
            return
        self.automation.reset(scenario)
        self.on_change()


def mock_controls_for(
    automation: Automation,
    on_change: Callable[[], None],
) -> Widget | None:
    """Return optional UI controls; core automations never import Textual."""
    if isinstance(automation, MockAutomation):
        return MockControls(automation, on_change)
    return None
