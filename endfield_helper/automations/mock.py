"""In-memory demo actions. No browser, disk storage, or OS scheduler is used."""

import asyncio
from enum import StrEnum
from pathlib import Path

from endfield_helper.app.model import AppModel
from endfield_helper.automations.model import Automation, ClaimResult
from endfield_helper.config import Config
from endfield_helper.profiles.model import Profile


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
        self.logged_in: set[tuple[Path, str]] = set()
        self.claimed: set[tuple[Path, str]] = set()

    def reset(self, scenario: MockScenario) -> None:
        """Start a scenario over without changing configuration records."""
        self.scenario = MockScenario(scenario)
        self.logged_in.clear()
        self.claimed.clear()

    @staticmethod
    def _identity(profile: Profile) -> tuple[Path, str]:
        # Renaming preserves login; choosing different storage selects a different
        # identity. Resolve without creating files, just as the browser would.
        return profile.data_dir.resolve(), profile.directory

    async def claim(self, profile: Profile) -> ClaimResult:
        await asyncio.sleep(self.delay)
        identity = self._identity(profile)
        if self.scenario == MockScenario.CONNECTION_ERROR:
            raise RuntimeError(
                "Simulated connection failure. Choose another scenario and retry."
            )
        if self.scenario == MockScenario.ALREADY_CLAIMED or identity in self.claimed:
            return ClaimResult.ALREADY_CLAIMED
        if (
            self.scenario == MockScenario.LOGIN_REQUIRED
            and identity not in self.logged_in
        ):
            return ClaimResult.LOGIN_REQUIRED
        self.claimed.add(identity)
        return ClaimResult.SUCCESS

    async def login(self, profile: Profile) -> None:
        await asyncio.sleep(self.delay)
        self.logged_in.add(self._identity(profile))


def demo_model(config: Config) -> AppModel:
    """Use real config records with an explicitly mocked Endfield implementation."""
    return AppModel(
        profiles=config.profiles,
        tasks=config.tasks,
        automations={"endfield": MockAutomation()},
    )
