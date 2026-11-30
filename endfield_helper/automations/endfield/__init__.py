"""Connect workspace actions to the existing Playwright workflow."""

from typing import ClassVar

from endfield_helper.automations.model import Automation, ClaimResult
from endfield_helper.profiles.model import Profile
from endfield_helper.reporting.protocol import Report

LOGIN_TIMEOUT_MINUTES = 30


class EndfieldAutomation(Automation):
    login_timeout_minutes: ClassVar[int | None] = LOGIN_TIMEOUT_MINUTES

    def __init__(self, report: Report) -> None:
        self.report = report

    async def claim(self, profile: Profile) -> ClaimResult:
        # Only interactive login should initialize a missing browser data root.
        if not profile.data_dir.is_dir():
            raise NotADirectoryError(
                f"Browser data directory is missing or invalid: {profile.data_dir}. "
                "Check the profile path or choose Log in to initialize it."
            )

        from endfield_helper.automations.endfield import workflow
        from endfield_helper.automations.endfield.browser import playwright_session

        async with playwright_session() as playwright:
            result = await workflow.claim_loop(
                playwright, profile=profile, report=self.report
            )
        if result is None:
            raise RuntimeError(
                "Claim did not finish. Check the browser or connection and try again."
            )
        return result

    async def login(self, profile: Profile) -> None:
        from endfield_helper.automations.endfield import workflow
        from endfield_helper.automations.endfield.browser import playwright_session

        async with playwright_session() as playwright:
            if not await workflow.manual_login(
                playwright, profile=profile, report=self.report
            ):
                raise RuntimeError("Login timed out. Choose Log in to try again.")
