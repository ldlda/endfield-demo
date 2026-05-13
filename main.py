import os
from pathlib import Path
import random
import time
from typing import TYPE_CHECKING

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Error as PlaywrightError,
)
from plyer import notification  # type: ignore

if TYPE_CHECKING:
    from plyer.facades import Notification

    notification: Notification

CHROME_DATA_DIR = Path(__file__).parent / "chrome-data-dir"
CHROME_DATA_DIR.mkdir(exist_ok=True)

LOGIN_TIMEOUT_MS = 4 * 60 * 1000


def launch_context(p, *, headless: bool):
    return p.chromium.launch_persistent_context(
        user_data_dir=CHROME_DATA_DIR,
        headless=headless,
    )


def print_and_notif(msg: str, title: str = "Login"):
    print(f"{title}: {msg}")
    appname = "lda's ef sign-in helper"
    # big Windows will disregard the app_name. Format the title instead
    wintitle = f"{appname}: {title}"
    notification.notify(
        title=wintitle if os.name == "nt" else title,
        message=msg,
        app_name=appname,  # big Windows will not care
        ticker=msg,
        timeout=5,
    )


def main():
    with sync_playwright() as p:
        context = launch_context(p, headless=True)

        page = context.new_page()
        page.goto("https://game.skport.com/endfield/sign-in")

        login_form = page.locator("form")
        container = page.locator("#lottie-container")

        deadline = time.time() + 60

        while time.time() < deadline:
            # need manual login
            if login_form.first.is_visible():
                print_and_notif(
                    "Please log in manually, then close the browser window."
                    " You have 4 minutes.",
                    title="Manual Login Required",
                )

                context.close()

                headful = launch_context(p, headless=False)

                page = headful.pages[0] if headful.pages else headful.new_page()
                page.goto("https://game.skport.com/endfield/sign-in")

                try:
                    headful.wait_for_event(
                        "close",
                        timeout=LOGIN_TIMEOUT_MS,
                    )

                    print_and_notif(
                        "Browser closed. Please rerun the script.",
                        title="Browser Closed",
                    )

                except PlaywrightTimeoutError:
                    print_and_notif(
                        "Login timeout reached. Please rerun the script.",
                        title="Login Timeout",
                    )
                    headful.close()

                break

            # happy path
            if container.first.is_visible():
                try:
                    container.first.click(
                        timeout=2000,
                        delay=random.randint(100, 300),
                    )

                    print_and_notif("Claimed successfully.", title="Success")
                    break

                except (PlaywrightTimeoutError, PlaywrightError) as e:
                    msg = str(e)

                    if (
                        "intercepts pointer events" in msg
                        and "completed-overlay" in msg
                    ):
                        print_and_notif(
                            "Work already completed elsewhere.", title="Already Claimed"
                        )
                        break

                    raise  # re-raise other exceptions

            page.wait_for_timeout(200)

        try:
            context.close()
        except PlaywrightError:  # ignore if already closed
            pass


if __name__ == "__main__":
    main()
