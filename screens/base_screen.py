import pygame
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.screen_manager import ScreenManager


class BaseScreen:
    def __init__(self):
        self._manager: "ScreenManager" = None

    def on_enter(self, manager: "ScreenManager") -> None:
        self._manager = manager

    def on_exit(self) -> None:
        pass

    def on_pause(self) -> None:
        pass

    def on_resume(self) -> None:
        pass

    def on_resize(self, size: tuple) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((6, 8, 18))

    # ── Helpers ──────────────────────────────────────────────────────────────

    def push(self, screen: "BaseScreen") -> None:
        if self._manager:
            self._manager.push(screen)

    def pop(self) -> None:
        if self._manager:
            self._manager.pop()

    def replace(self, screen: "BaseScreen") -> None:
        if self._manager:
            self._manager.replace(screen)

    def clear_and_push(self, screen: "BaseScreen") -> None:
        if self._manager:
            self._manager.clear_and_push(screen)
