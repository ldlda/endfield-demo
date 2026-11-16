"""Tool to help with endfield sign-in rewards.

It will notify you if you need to log in manually, and then
wait for you to close the browser after logging in.

If the rewards are claimed successfully, it will notify you as well.

If the rewards have already been claimed, it will let you know.
"""

import argparse
import asyncio
import logging
import os
import random
import sys
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from inspect import isawaitable
from itertools import count
from math import ceil
from pathlib import Path
from typing import Any

from desktop_notifier import DesktopNotifier, Icon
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
from rich.logging import RichHandler

# resources and constants

APP_NAME = "lda's ef sign-in helper"
ROOT_DIR = Path(__file__).parent.parent

CHROME_DATA_DIR = (
    Path(os.environ.get("LDA_CHROME_DATA_DIR") or ROOT_DIR) / "chrome-data-dir"
)

# Wheels place the icon inside the package; source checkouts keep resources at root.
EF_ICON_PATH = Path(__file__).parent / "resources" / "ef_icon.ico"
if not EF_ICON_PATH.is_file():
    EF_ICON_PATH = ROOT_DIR / "resources" / "ef_icon.ico"

LOGIN_TIMEOUT_MS = 30 * 60 * 1000
CLAIM_TIMEOUT_MS = 90 * 1000

URL = "https://game.skport.com/endfield/sign-in"

DESKTOP_NOTIFIER = DesktopNotifier(app_name=APP_NAME, app_icon=Icon(EF_ICON_PATH))

logger = logging.getLogger(__name__)


def configure_logging(*, unattended: bool) -> None:
    """Use one console handler, or a file when launched without standard streams."""
    if sys.stderr is None:
        log_root = (
            Path(os.environ.get("LOCALAPPDATA", ROOT_DIR)) / "endfield-helper" / "logs"
        )
        log_root.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_root / "signin.log", encoding="utf-8")
    elif unattended:
        handler = logging.StreamHandler(sys.stderr)
    else:
        handler = RichHandler(rich_tracebacks=True)
    # Configure only this module; importing it must not change the host app's logs.
    for previous in logger.handlers[:]:
        logger.removeHandler(previous)
        previous.close()
    logger.addHandler(handler)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(message)s"))
    logger.setLevel(logging.INFO)
    logger.propagate = False


@asynccontextmanager
async def launch_context(p: Playwright, *, headless: bool, **kwargs):
    """Own the browser context so every exit path closes its profile."""
    CHROME_DATA_DIR.mkdir(parents=True, exist_ok=True)
    async with await p.chromium.launch_persistent_context(
        user_data_dir=CHROME_DATA_DIR,
        headless=headless,
        **kwargs,
    ) as context:
        yield context


@asynccontextmanager
async def _playwright():
    """Finish driver startup before cleaning up a cancellation during startup.

    A context manager cannot run its exit hook if its entry was interrupted.
    Shield only startup, then stop the resulting driver before propagating
    cancellation. The actual browser work remains cancellable.
    """
    manager = async_playwright()
    startup = asyncio.create_task(manager.start())
    try:
        p = await asyncio.shield(startup)
    except asyncio.CancelledError:
        (result,) = await asyncio.gather(startup, return_exceptions=True)
        if not isinstance(result, BaseException):
            await result.stop()
        raise
    try:
        yield p
    finally:
        await p.stop()


async def notify(
    msg: str,
    title: str = "Login",
    *,
    notifier=DESKTOP_NOTIFIER,
    on_clicked: Callable[[], Any] | None = None,
):
    """Report a result without making notification delivery a workflow failure."""
    logger.info("%s: %s", title, msg)
    try:
        await notifier.send(title=title, message=msg, timeout=5, on_clicked=on_clicked)
    except Exception:
        # Non-interactive sessions may have no notification service. Cancellation
        # still propagates because CancelledError is not an Exception subclass.
        logger.warning("Could not deliver desktop notification.", exc_info=True)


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


class LoginNeededError(Exception):
    """Raised when manual login is required."""


async def click_loop(page: Page):
    """Loop that attempts to click the claim button until successful or already claimed.

    May run indefinitely if the claim button is not visible or the page is not ready."""
    container: Locator = page.locator("#lottie-container").first

    logger.debug("Waiting for claim button to be visible.")
    await container.wait_for(timeout=0)  # wait for visible

    # at this point, the page is ready.
    logger.debug("Claim button is visible, checking claim state.")
    if await already_claimed(container):
        await notify(
            "Work already completed elsewhere.",
            title="Already Claimed",
        )
        logger.info("Already claimed, exiting click loop.")
        return
    logger.debug("Starting click loop.")
    for t in count(1):  # can be interrupted by timeout at any await point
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
                await notify(
                    "Claimed successfully.",
                    title="Success",
                )
            else:
                await notify(
                    f"Claimed successfully after {t} attempts.",  # consistently 2, why?
                    title="Success",
                )

            logger.info("Claimed successfully after %d attempt(s).", t)
            return


async def claim_loop(p: Playwright) -> bool:
    """Loop that attempts to claim the reward until successful or already claimed.

    Does have a timeout.

    Raises:
        :class:`LoginNeededError`: If manual login is required.
        other exceptions may be raised if there are unexpected errors during the claim process.

    Returns:
        True: If the reward is claimed successfully or already claimed.
        False: If the reward is not claimed and the timeout is reached.
    """
    # A login request is recoverable; selector/network failures propagate to the
    # caller. The deadline bounds polling if the site's markup changes.
    async with launch_context(p, headless=True) as context:
        page = await context.new_page()
        await page.goto(URL)
        logger.debug("Page loaded.")

        # Race login detection, claiming, and page closure under one deadline.
        tasks: list[asyncio.Task] = [
            asyncio.create_task(wait_for_manual_login(page, timeout=0)),
            asyncio.create_task(click_loop(page)),
            asyncio.create_task(page.wait_for_event("close")),
        ]

        try:
            done, _ = await asyncio.wait(
                tasks,
                timeout=CLAIM_TIMEOUT_MS / 1000,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            # Stop and retrieve workers before closing their page, even on Ctrl+C.
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    if not done:
        logger.warning("Claim attempt timed out after %ds.", CLAIM_TIMEOUT_MS // 1000)
        return False

    if tasks[0] in done:
        tasks[0].result()
        logger.info("Manual login required.")
        raise LoginNeededError("Manual login required.")
    if tasks[1] in done:
        tasks[1].result()
        logger.debug("Claim worker finished.")
        return True
    if tasks[2] in done:
        logger.warning("Browser page closed before claim completed.")
        return False  # page closed

    return False  # should never happen, but just in case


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


async def manual_login(p: Playwright) -> bool:
    """Handle manual login process.

    Returns:
        bool: True if browser was closed manually, False if timeout occurred.
    """
    async with launch_context(p, headless=False) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(URL)

        logger.info(
            "Manual login required. Waiting for user to log in and close the browser."
        )
        await notify(
            f"Please log in manually and close the browser. You have {LOGIN_TIMEOUT_MS // (60 * 1000)} minute(s).",
            title="Manual Login Required",
            on_clicked=lambda: asyncio.create_task(focus_page(page)),
        )

        close_task = asyncio.create_task(
            context.wait_for_event(
                "close",
                timeout=LOGIN_TIMEOUT_MS,
            )
        )

        async def notify_schedule_callback(remaining: float):
            minutes, seconds = divmod(ceil(remaining), 60)
            logger.info("Manual login timeout in %dm %ds.", minutes, seconds)
            await notify(
                f"Manual login timeout in {minutes}m {seconds}s. Click to return.",
                title="Manual Login Timeout",
                on_clicked=lambda: asyncio.create_task(focus_page(page)),
            )

        wake_task = asyncio.create_task(
            notify_schedule(LOGIN_TIMEOUT_MS / 1000, callback=notify_schedule_callback)
        )

        try:
            done, _ = await asyncio.wait(
                {close_task, wake_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            close_task_finished_first = close_task in done
        finally:
            # Neither the reminder timer nor the close watcher may outlive login.
            for task in (close_task, wake_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(close_task, wake_task, return_exceptions=True)

    if not close_task_finished_first:
        wake_task.result()
        logger.warning("Manual login timed out.")
        return False

    try:
        close_task.result()
    except PlaywrightTimeoutError:
        logger.warning("Manual login timed out.")
        return False

    logger.info("Manual login browser closed by user.")
    return True


async def program2(nogui: bool = False) -> int:
    """Main program logic for sign-in automation.

    Logic here may be subject to change in future versions.
    """
    logger.info("Starting sign-in automation.")
    async with _playwright() as p:
        try:
            logger.info(
                "Attempting to claim reward",
            )
            if await claim_loop(p):
                logger.info("Sign-in reward workflow completed.")
                return 0

            await notify(
                "Timed out trying to claim the reward. Please rerun the script.",
                title="Timeout",
            )
            return 1
        except LoginNeededError:
            if nogui:
                logger.warning(
                    "Manual login required, but running in unattended mode. Exiting."
                )
                return 1

        logger.info("Opening browser for manual authentication.")
        if not await manual_login(p):
            await notify(
                "Login timeout reached. Please rerun the script.",
                title="Login Timeout",
            )
            return 1
        logger.info("Manual authentication finished. Retrying claim.")
        try:
            if await claim_loop(p):
                logger.info("Sign-in reward workflow completed.")
                return 0
        except LoginNeededError:
            logger.warning("Manual authentication failed; login is still required.")
            await notify(
                "Still not logged in. Please check your session.",
                title="Login Failed",
            )
            return 1
        logger.debug("timed out again, why!")
        return 1


def cli():
    """Command-line interface entry point."""

    parser = argparse.ArgumentParser(
        description="Automate sign-in rewards for Endfield."
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--manual-login",
        action="store_true",
        help="Open browser for manual login and wait for user to close it.",
    )

    mode.add_argument(
        "--unattended",
        action="store_true",
        help="Run in unattended mode without user interaction.",
    )

    return parser.parse_args()


def main() -> int:
    """Run the standalone browser workflow and return a process exit code."""

    async def run_program():
        args = cli()
        configure_logging(unattended=args.unattended)
        try:
            if args.manual_login:
                async with _playwright() as p:
                    return not await manual_login(p)
            else:
                return await program2(nogui=args.unattended)
        except Exception as e:
            logger.exception("Unhandled exception in sign-in helper.")
            await notify(
                f"An error occurred\n{e!s}",
                title="Error",
            )
            raise

    try:
        return asyncio.run(run_program())
    except KeyboardInterrupt:
        # asyncio.run cancels and unwinds the coroutine before raising this.
        logger.info("Interrupted by user.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
