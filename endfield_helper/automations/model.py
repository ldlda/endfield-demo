"""Contracts shared by automation implementations and their callers."""

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import ClassVar

from endfield_helper.profiles.model import Profile


class ClaimResult(StrEnum):
    """Domain outcomes; callers choose how to display or report them."""

    SUCCESS = "success"
    ALREADY_CLAIMED = "already_claimed"
    LOGIN_REQUIRED = "login_required"


class AutomationCleanupTimeout(TimeoutError):
    """An automation did not finish shutdown within its cleanup budget."""


class Automation(ABC):
    """Interpret profile settings without depending on screens or scheduling."""

    login_timeout_minutes: ClassVar[int | None] = None

    @abstractmethod
    async def claim(self, profile: Profile) -> ClaimResult:
        """Attempt a claim without opening interactive login."""

    @abstractmethod
    async def login(self, profile: Profile) -> None:
        """Complete login; errors and cancellation may propagate."""
