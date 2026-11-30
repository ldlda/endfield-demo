"""Own the Playwright driver and persistent Chromium contexts for Endfield."""

import asyncio
import os
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import BrowserContext, Playwright, async_playwright

from endfield_helper.automations.model import AutomationCleanupTimeout
from endfield_helper.profiles.model import Profile

ROOT_DIR = Path(__file__).parents[3]
CHROME_DATA_DIR = (
    Path(os.environ.get("LDA_CHROME_DATA_DIR") or ROOT_DIR) / "chrome-data-dir"
)

DRIVER_START_TIMEOUT = 15
BROWSER_CLEANUP_TIMEOUT = 5


@asynccontextmanager
async def launch_context(
    p: Playwright, *, headless: bool, profile: Profile | None = None, **kwargs
) -> AsyncGenerator[BrowserContext]:
    """Own the browser context so every exit path closes its profile."""
    data_dir = profile.data_dir if profile else CHROME_DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    if profile is not None:
        # Full Chromium uses the same profile in visible and headless runs.
        kwargs.update(
            channel="chromium", args=[f"--profile-directory={profile.directory}"]
        )

    kwargs.update(
        user_data_dir=data_dir,
        headless=headless,
    )
    context = await p.chromium.launch_persistent_context(**kwargs)
    try:
        yield context
    finally:
        try:
            async with asyncio.timeout(BROWSER_CLEANUP_TIMEOUT):
                await context.close()
        except TimeoutError as error:
            raise AutomationCleanupTimeout(
                f"Chromium did not close within {BROWSER_CLEANUP_TIMEOUT} seconds."
            ) from error


async def _stop_playwright(playwright: Playwright) -> None:
    """Give the driver a bounded window to release the browser process."""
    try:
        async with asyncio.timeout(BROWSER_CLEANUP_TIMEOUT):
            await playwright.stop()
    except TimeoutError as error:
        raise AutomationCleanupTimeout(
            f"Playwright driver did not stop within {BROWSER_CLEANUP_TIMEOUT} seconds."
        ) from error


@asynccontextmanager
async def playwright_session() -> AsyncGenerator[Playwright]:
    """Finish driver startup before cleaning up a cancellation during startup.

    A context manager cannot run its exit hook if its entry was interrupted.
    Wait for startup independently so cancellation can stop the resulting
    driver before propagating. The actual browser work remains cancellable.
    """
    if getattr(sys, "frozen", False):
        # The release ships Chromium alongside Playwright's driver.
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")
    manager = async_playwright()
    startup = asyncio.create_task(
        asyncio.wait_for(manager.start(), timeout=DRIVER_START_TIMEOUT)
    )
    try:
        # Waiting on the task set leaves startup alive if the caller cancels.
        await asyncio.wait({startup})
        p = startup.result()
    except asyncio.CancelledError:
        (result,) = await asyncio.gather(startup, return_exceptions=True)
        if isinstance(result, TimeoutError):
            raise AutomationCleanupTimeout(
                f"Playwright driver startup did not finish within {DRIVER_START_TIMEOUT} seconds."
            ) from result
        if not isinstance(result, BaseException):
            await _stop_playwright(result)
        raise
    except TimeoutError as error:
        raise TimeoutError(
            f"Playwright did not start within {DRIVER_START_TIMEOUT} seconds."
        ) from error
    try:
        yield p
    finally:
        await _stop_playwright(p)
