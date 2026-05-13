from pathlib import Path
import random
import time

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Error as PlaywrightError,
)

CHROME_DATA_DIR = Path(__file__).parent / "chrome-data-dir"
CHROME_DATA_DIR.mkdir(exist_ok=True)

LOGIN_TIMEOUT_MS = 4 * 60 * 1000


def launch_context(p, *, headless: bool):
    return p.chromium.launch_persistent_context(
        user_data_dir=CHROME_DATA_DIR,
        headless=headless,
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
                print("Please log in manually, then close the browser window.")

                context.close()

                headful = launch_context(p, headless=False)

                page = headful.pages[0] if headful.pages else headful.new_page()
                page.goto("https://game.skport.com/endfield/sign-in")

                try:
                    headful.wait_for_event(
                        "close",
                        timeout=LOGIN_TIMEOUT_MS,
                    )

                    print("Browser closed. Please rerun the script.")

                except PlaywrightTimeoutError:
                    print("Login timeout reached.")
                    headful.close()

                break

            # happy path
            if container.first.is_visible():
                try:
                    container.first.click(
                        timeout=2000,
                        delay=random.randint(100, 300),
                    )

                    print("clicked")
                    break

                except (PlaywrightTimeoutError, PlaywrightError) as e:
                    msg = str(e)

                    if (
                        "intercepts pointer events" in msg
                        and "completed-overlay" in msg
                    ):
                        print("Work already completed elsewhere.")
                        break

                    raise  # re-raise other exceptions

            page.wait_for_timeout(200)

        try:
            context.close()
        except:
            pass


if __name__ == "__main__":
    main()
