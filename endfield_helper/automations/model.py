"""Contracts shared by automation implementations and their callers."""

from abc import ABC, abstractmethod
from enum import StrEnum

from endfield_helper.profiles.model import Profile


class ClaimResult(StrEnum):
    """Domain outcomes; callers choose how to display or report them."""

    SUCCESS = "success"
    ALREADY_CLAIMED = "already_claimed"
    LOGIN_REQUIRED = "login_required"


class Automation(ABC):
    """Interpret profile settings without depending on screens or scheduling."""

    @abstractmethod
    async def claim(self, profile: Profile) -> ClaimResult:
        """Attempt a claim without opening interactive login."""

    @abstractmethod
    async def login(self, profile: Profile) -> None:
        """Complete login; errors and cancellation may propagate."""
