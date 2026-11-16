"""In-memory demo actions. No browser, disk storage, or OS scheduler is used."""

import asyncio
from enum import StrEnum

from endfield_helper.config import Config
from endfield_helper.tasks import AppModel, Automation, ClaimResult, Profile


class MockScenario(StrEnum):
    LOGIN_REQUIRED = "login"
    SUCCESS = "success"
    ALREADY_CLAIMED = "already"
    CONNECTION_ERROR = "error"


class MockAutomation(Automation):
    """Simulate results while keeping login/claim state per saved identity."""

    def __init__(self, delay: float = 0.6) -> None:
        self.delay = delay
        self.scenario = MockScenario.LOGIN_REQUIRED
        self.logged_in: set[str] = set()
        self.claimed: set[str] = set()

    def reset(self, scenario: MockScenario) -> None:
        """Start a scenario over without changing configuration records."""
        self.scenario = MockScenario(scenario)
        self.logged_in.clear()
        self.claimed.clear()

    async def claim(self, profile: Profile) -> ClaimResult:
        await asyncio.sleep(self.delay)
        if self.scenario == MockScenario.CONNECTION_ERROR:
            raise RuntimeError(
                "Simulated connection failure. Choose another scenario and retry."
            )
        if self.scenario == MockScenario.ALREADY_CLAIMED or profile.id in self.claimed:
            return ClaimResult.ALREADY_CLAIMED
        if (
            self.scenario == MockScenario.LOGIN_REQUIRED
            and profile.id not in self.logged_in
        ):
            return ClaimResult.LOGIN_REQUIRED
        self.claimed.add(profile.id)
        return ClaimResult.SUCCESS

    async def login(self, profile: Profile) -> None:
        await asyncio.sleep(self.delay)
        self.logged_in.add(profile.id)


def demo_model(config: Config) -> AppModel:
    """Use real config records with an explicitly mocked Endfield implementation."""
    return AppModel(
        profiles=config.profiles,
        tasks=config.tasks,
        automations={"endfield": MockAutomation()},
    )
