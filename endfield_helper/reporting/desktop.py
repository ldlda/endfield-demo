"""Send ordinary OS notifications so Windows can apply Do Not Disturb."""

from collections.abc import Callable
from pathlib import Path

from desktop_notifier import DesktopNotifier, Icon


def _notification_icon() -> Icon:
    """Use the bundled icon in a wheel and the source asset in a checkout."""
    package_root = Path(__file__).resolve().parents[1]
    resource = Path("resources") / "ef_icon.ico"
    bundled = package_root / resource
    return Icon(bundled if bundled.is_file() else package_root.parent / resource)


class DesktopFlyouts:
    """Keep one notifier per reporter and initialize it on first delivery."""

    def __init__(self, app_name: str = "Endfield Helper") -> None:
        self.app_name = app_name
        self.notifier: DesktopNotifier | None = None

    async def __call__(
        self, message: str, title: str, on_clicked: Callable[[], object] | None
    ) -> None:
        if self.notifier is None:
            self.notifier = DesktopNotifier(
                app_name=self.app_name, app_icon=_notification_icon()
            )
        await self.notifier.send(
            title=title, message=message, on_clicked=on_clicked, timeout=5
        )
