"""Connect workspace actions to the existing Playwright workflow."""

from endfield_helper.automations.endfield.reporting import Report
from endfield_helper.automations.model import Automation, ClaimResult
from endfield_helper.profiles.model import Profile


class EndfieldAutomation(Automation):
    def __init__(self, report: Report) -> None:
        self.report = report

    async def claim(self, profile: Profile) -> ClaimResult:
        from endfield_helper.automations.endfield import workflow

        async with workflow._playwright() as playwright:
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

        async with workflow._playwright() as playwright:
            if not await workflow.manual_login(
                playwright, profile=profile, report=self.report
            ):
                raise RuntimeError("Login timed out. Choose Log in to try again.")
