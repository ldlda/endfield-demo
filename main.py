from pathlib import Path
import random
import time

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


def main():
    # user_data_dir = "C:\\Users\\Admin\\AppData\\Local\\Google\\Chrome\\User Data"
    # not usable because New Chrome blocks this. to fight malware.
    # chrome_exe = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            # user_data_dir,
            user_data_dir=Path(__file__).parent / "chrome-data-dir",
            # executable_path=chrome_exe,
            # args=[
            #     "--profile-directory=Default",
            # ],
            headless=False,
        )

        page = context.new_page()

        page.goto("https://game.skport.com/endfield/sign-in")
        login_form = page.locator("form")
        container = page.locator("#lottie-container")

        now = time.time()
        while time.time() - now < 60:
            if login_form.first.is_visible():
                print("Please log in manually and then close the browser.")
                page.wait_for_event("close")  # god damn
                break

            if container.first.is_visible():
                try:
                    container.first.click(timeout=2000, delay=random.randint(100, 300))
                    print("clicked")
                    break
                except (TimeoutError, PlaywrightTimeoutError) as e:
                    if all(
                        x in str(e)
                        for x in ("intercepts pointer events", "completed-overlay")
                    ):
                        print("Work done somewhere else, exiting...")
                        break

            page.wait_for_timeout(200)

        page.close()
        context.close()


if __name__ == "__main__":
    main()
