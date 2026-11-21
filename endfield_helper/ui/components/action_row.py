"""Directional focus navigation using Textual's Tab focus chain."""

from typing import Literal

from textual.containers import Horizontal
from textual.events import Key


class ActionRow(Horizontal):
    """Move focus among tabbable descendants along the configured axis."""

    def __init__(
        self, *, axis: Literal["horizontal", "vertical"] = "horizontal", id: str
    ) -> None:
        super().__init__(id=id)
        self.axis = axis
        if axis == "vertical":
            self.styles.layout = "vertical"

    def on_key(self, event: Key) -> None:
        previous, following = (
            ("left", "right") if self.axis == "horizontal" else ("up", "down")
        )
        if event.key not in (previous, following):
            return
        screen = self.screen
        # Keep widget bindings such as OptionList's Up/Down and Select's arrows.
        binding = screen.active_bindings.get(event.key)
        focused = screen.focused
        if binding is not None and binding.enabled:
            # A scroll binding with no overflow would otherwise eat the arrow.
            scroll_size = (
                (
                    focused.max_scroll_x
                    if self.axis == "horizontal"
                    else focused.max_scroll_y
                )
                if focused is not None
                else 0
            )
            if not binding.binding.action.startswith("scroll_") or scroll_size:
                return
        descendants = set(self.walk_children())
        stops = [widget for widget in screen.focus_chain if widget in descendants]
        if focused is None or focused not in stops or len(stops) < 2:
            return
        step = 1 if event.key == following else -1
        stops[(stops.index(focused) + step) % len(stops)].focus()
        event.stop()
        event.prevent_default()
