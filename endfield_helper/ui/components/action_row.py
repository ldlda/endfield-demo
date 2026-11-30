"""Directional focus navigation using Textual's Tab focus chain."""

from typing import ClassVar, Literal

from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.events import Key
from textual.widget import Widget


class ActionRow(Horizontal):
    """Move focus among tabbable descendants along the configured axis."""

    _PREVIOUS = Binding.Group("Focus Previous", compact=True)
    _NEXT = Binding.Group("Focus Next", compact=True)
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding(
            "left", "row_previous('horizontal')", "Focus Previous", group=_PREVIOUS
        ),
        Binding("up", "row_previous('vertical')", "Focus Previous", group=_PREVIOUS),
        Binding("shift+tab", "app.focus_previous", "Focus Previous", group=_PREVIOUS),
        Binding("right", "row_next('horizontal')", "Focus Next", group=_NEXT),
        Binding("down", "row_next('vertical')", "Focus Next", group=_NEXT),
        Binding("tab", "app.focus_next", "Focus Next", group=_NEXT),
    ]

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
        binding = self.screen.active_bindings.get(event.key)
        focused = self.screen.focused
        if (
            binding is None
            or not binding.enabled
            or not binding.binding.action.startswith("scroll_")
            or focused is None
        ):
            return
        # Native row bindings handle normal focus. An idle scroll binding can
        # mask them, so keep the fallback only when there is nothing to scroll.
        scroll_size = (
            focused.max_scroll_x if self.axis == "horizontal" else focused.max_scroll_y
        )
        if not scroll_size and self._move_focus(1 if event.key == following else -1):
            event.stop()
            event.prevent_default()

    def _focus_stops(self) -> list[Widget]:
        descendants = set(self.walk_children())
        return [widget for widget in self.screen.focus_chain if widget in descendants]

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in {"row_previous", "row_next"}:
            return parameters == (self.axis,) and len(self._focus_stops()) > 1
        return super().check_action(action, parameters)

    def _move_focus(self, step: int) -> bool:
        stops = self._focus_stops()
        focused = self.screen.focused
        if focused is None or focused not in stops or len(stops) < 2:
            return False
        stops[(stops.index(focused) + step) % len(stops)].focus()
        return True

    def action_row_previous(self, _axis: str) -> None:
        self._move_focus(-1)

    def action_row_next(self, _axis: str) -> None:
        self._move_focus(1)
