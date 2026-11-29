"""Shared Playwright workflow for Endfield sign-in rewards."""

import asyncio
import logging
import os
import random
import sys
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from inspect import isawaitable
from math import ceil
from pathlib import Path

from playwright.async_api import (
    Error as PlaywrightError,
)
from playwright.async_api import (
    Locator,
    Page,
    Playwright,
    async_playwright,
)
from playwright.async_api import (
    TimeoutError as PlaywrightTimeoutError,
)

from endfield_helper.automations.endfield import LOGIN_TIMEOUT_MINUTES
from endfield_helper.automations.model import AutomationCleanupTimeout, ClaimResult
from endfield_helper.profiles.model import Profile
from endfield_helper.reporting import Reporter
from endfield_helper.reporting.desktop import DesktopFlyouts
from endfield_helper.reporting.protocol import Report

# resources and constants

APP_NAME = "lda's ef sign-in helper"
ROOT_DIR = Path(__file__).parents[3]

CHROME_DATA_DIR = (
    Path(os.environ.get("LDA_CHROME_DATA_DIR") or ROOT_DIR) / "chrome-data-dir"
)

LOGIN_TIMEOUT_MS = LOGIN_TIMEOUT_MINUTES * 60 * 1000
CLAIM_TIMEOUT_MS = 90 * 1000
DRIVER_START_TIMEOUT = 15
BROWSER_CLEANUP_TIMEOUT = 5

URL = "https://game.skport.com/endfield/sign-in"

logger = logging.getLogger(__name__)
_standalone_reporter = Reporter(logger, DesktopFlyouts(APP_NAME))


@asynccontextmanager
async def launch_context(
    p: Playwright, *, headless: bool, profile: Profile | None = None, **kwargs
):
    """Own the browser context so every exit path closes its profile."""
    data_dir = profile.data_dir if profile else CHROME_DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    if profile is not None:
        # Full Chromium uses the same profile in visible and headless runs.
        kwargs.update(
            channel="chromium", args=[f"--profile-directory={profile.directory}"]
        )
    context = await p.chromium.launch_persistent_context(
        user_data_dir=data_dir,
        headless=headless,
        **kwargs,
    )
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
async def _playwright():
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


async def notify(
    message: str,
    title: str = "Login",
    *,
    on_clicked: Callable[[], object] | None = None,
) -> None:
    """Keep the standalone default title while sharing notification delivery."""
    await _standalone_reporter(message, title=title, on_clicked=on_clicked)


async def wait_for_manual_login(page: Page, *, timeout: int = LOGIN_TIMEOUT_MS):
    """Wait for the login form; timeout=0 waits until cancelled."""
    await page.locator("form").first.wait_for(timeout=timeout)
    logger.info("Manual login detected, form is visible.")


async def already_claimed(container: Locator):
    # language=javascript
    fn = """
  /** @param {HTMLElement} el */
  (el) => {
    return [...el.parentElement.children].some(
      (x) => x !== el && x.id === "completed-overlay" && x.checkVisibility?.(),
    );
  };
    """
    return await container.evaluate(fn)


async def click_loop(page: Page, *, report: Report = notify) -> ClaimResult:
    """Loop that attempts to click the claim button until successful or already claimed.

    May run indefinitely if the claim button is not visible or the page is not ready."""
    container: Locator = page.locator("#lottie-container").first

    logger.debug("Waiting for claim button to be visible.")
    await container.wait_for(timeout=0)  # wait for visible

    # at this point, the page is ready.
    logger.debug("Claim button is visible, checking claim state.")
    if await already_claimed(container):
        await report(
            "Work already completed elsewhere.",
            title="Already Claimed",
        )
        logger.info("Already claimed, exiting click loop.")
        return ClaimResult.ALREADY_CLAIMED
    logger.debug("Starting click loop.")
    t = 0
    while True:  # The claim deadline cancels polling at an await point.
        t += 1
        await asyncio.sleep(
            3
        )  # wait a bit before clicking. Theres an intro to this site.
        logger.debug("Attempt %d: Clicking claim button.", t)
        try:
            await container.click(
                timeout=3000,
                delay=random.randint(100, 300),
                # we checked for visibility manually. This will probs work.
                force=True,
            )
        except PlaywrightTimeoutError:
            logger.debug("Attempt %d: Click timed out.", t)
        except PlaywrightError:
            logger.debug("Attempt %d: Playwright error during click.", t, exc_info=True)

        logger.debug("Attempt %d: Checking claim state.", t)

        if await already_claimed(container):  # what a fucking mess
            if t == 1:
                await report(
                    "Claimed successfully.",
                    title="Success",
                )
            else:
                await report(
                    f"Claimed successfully after {t} attempts.",  # consistently 2, why?
                    title="Success",
                )

            logger.info("Claimed successfully after %d attempt(s).", t)
            return ClaimResult.SUCCESS


async def claim_loop(
    p: Playwright,
    *,
    profile: Profile | None = None,
    report: Report = notify,
    timeout_ms: int = CLAIM_TIMEOUT_MS,
) -> ClaimResult | None:
    """Loop that attempts to claim the reward until successful or already claimed.

    `timeout_ms` limits the claim phase after the page loads.

    Raises:
        other exceptions may be raised if there are unexpected errors during the claim process.

    Returns:
        The claim outcome if claiming finishes.
        None if the deadline expires or the page closes.
    """
    # A login request is recoverable; selector/network failures propagate to the
    # caller. The deadline bounds polling if the site's markup changes.
    if timeout_ms <= 0:
        raise ValueError("Claim timeout must be positive.")
    async with launch_context(p, headless=True, profile=profile) as context:
        page = await context.new_page()
        await page.goto(URL)
        logger.debug("Page loaded.")

        # Race login detection, claiming, and page closure under one deadline.
        tasks: list[asyncio.Task] = [
            asyncio.create_task(wait_for_manual_login(page, timeout=0)),
            asyncio.create_task(click_loop(page, report=report)),
            asyncio.create_task(page.wait_for_event("close", timeout=0)),
        ]

        try:
            done, _ = await asyncio.wait(
                tasks,
                timeout=timeout_ms / 1000,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            # Stop and retrieve workers before closing their page, even on Ctrl+C.
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    if not done:
        logger.warning("Claim attempt timed out after %gs.", timeout_ms / 1000)
        return None

    if tasks[0] in done:
        tasks[0].result()
        logger.info("Manual login required.")
        return ClaimResult.LOGIN_REQUIRED
    if tasks[1] in done:
        logger.debug("Claim worker finished.")
        return tasks[1].result()
    if tasks[2] in done:
        logger.warning("Browser page closed before claim completed.")
        return None  # page closed

    return None  # should never happen, but just in case


async def focus_page(page: Page):
    """Focus the page by bringing it to the front."""
    if page.is_closed():
        return
    try:
        await page.bring_to_front()
        logger.debug("Brought page to front.")
    except PlaywrightError:
        pass  # Page/context closed in the meantime.


async def notify_schedule(
    duration: float,
    callback: Callable[[float], None | Awaitable[None]] | None = None,
    *,
    checkpoints: tuple[float, ...] = (1800, 900, 600, 300, 180, 120, 60),
):
    """Run callback at selected remaining-time checkpoints.

    Args:
        duration (float): Total duration in seconds.
        callback (Callable[[float], None | Awaitable[None]] | None): Callback function to be called at each checkpoint. It receives the remaining time in seconds as an argument.
        checkpoints (tuple[float, ...]): Checkpoints in seconds at which the callback will be called. Default is (1800, 900, 600, 300, 180, 120, 60).
    """

    loop = asyncio.get_running_loop()
    deadline = loop.time() + duration

    for target_remaining in sorted(checkpoints, reverse=True):
        if duration - target_remaining < 1:  # give it a second
            continue

        await asyncio.sleep(max(0, deadline - target_remaining - loop.time()))

        if callback is not None:
            remaining = max(0, deadline - loop.time())
            result = callback(remaining)
            if isawaitable(result):
                await result
    await asyncio.sleep(max(0, deadline - loop.time()))


async def manual_login(
    p: Playwright,
    *,
    profile: Profile | None = None,
    report: Report = notify,
    timeout_ms: int = LOGIN_TIMEOUT_MS,
) -> bool:
    """Handle manual login process.

    `timeout_ms` limits how long the browser can stay open after the page loads.

    Returns:
        bool: True if browser was closed manually, False if timeout occurred.
    """
    if timeout_ms <= 0:
        raise ValueError("Manual login timeout must be positive.")
    duration = (
        f"{timeout_ms // 60_000} minute(s)"
        if timeout_ms % 60_000 == 0
        else f"{timeout_ms / 1000:g} second(s)"
    )
    async with launch_context(p, headless=False, profile=profile) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(URL)

        logger.info(
            "Manual login required. Waiting for user to log in and close the browser."
        )
        closed = asyncio.Event()

        def mark_closed(_context: object = None) -> None:
            closed.set()

        # Register synchronously before reporting, which can suspend while closing.
        context.on("close", mark_closed)

        async def notify_schedule_callback(remaining: float):
            minutes, seconds = divmod(ceil(remaining), 60)
            logger.info("Manual login timeout in %dm %ds.", minutes, seconds)
            await report(
                f"Manual login timeout in {minutes}m {seconds}s. Click to return.",
                title="Manual Login Timeout",
                on_clicked=lambda: asyncio.create_task(focus_page(page)),
            )

        close_task = asyncio.create_task(closed.wait())
        wake_task = asyncio.create_task(
            notify_schedule(timeout_ms / 1000, callback=notify_schedule_callback)
        )

        try:
            await report(
                f"Please log in manually and close the browser. You have {duration}.",
                title="Manual Login Required",
                on_clicked=lambda: asyncio.create_task(focus_page(page)),
            )
            done, _ = await asyncio.wait(
                {close_task, wake_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            close_task_finished_first = close_task in done
        finally:
            context.remove_listener("close", mark_closed)
            # Neither the reminder timer nor the close watcher may outlive login.
            for task in (close_task, wake_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(close_task, wake_task, return_exceptions=True)

    if not close_task_finished_first:
        wake_task.result()
        logger.warning("Manual login timed out.")
        return False

    logger.info("Manual login browser closed by user.")
    return True
