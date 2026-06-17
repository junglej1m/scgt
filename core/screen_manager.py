import pygame
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from screens.base_screen import BaseScreen


class ScreenManager:
    def __init__(self, surface: pygame.Surface):
        self._surface = surface
        self._stack: List["BaseScreen"] = []
        self._transition_alpha: int = 0
        self._transitioning: bool = False
        self._transition_dir: int = 1

    @property
    def surface(self) -> pygame.Surface:
        return self._surface

    def resize(self, surface: pygame.Surface) -> None:
        self._surface = surface
        for screen in self._stack:
            screen.on_resize(surface.get_size())

    def push(self, screen: "BaseScreen") -> None:
        if self._stack:
            self._stack[-1].on_pause()
        self._stack.append(screen)
        screen.on_enter(self)

    def pop(self) -> bool:
        if len(self._stack) <= 1:
            return False
        self._stack[-1].on_exit()
        self._stack.pop()
        if self._stack:
            self._stack[-1].on_resume()
        return True

    def replace(self, screen: "BaseScreen") -> None:
        if self._stack:
            self._stack[-1].on_exit()
            self._stack.pop()
        self._stack.append(screen)
        screen.on_enter(self)

    def clear_and_push(self, screen: "BaseScreen") -> None:
        while self._stack:
            self._stack[-1].on_exit()
            self._stack.pop()
        self._stack.append(screen)
        screen.on_enter(self)

    @property
    def top(self) -> Optional["BaseScreen"]:
        return self._stack[-1] if self._stack else None

    def is_empty(self) -> bool:
        return not self._stack

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._stack:
            self._stack[-1].handle_event(event)

    def update(self, dt: float) -> None:
        if self._stack:
            self._stack[-1].update(dt)

    def draw(self) -> None:
        if self._stack:
            self._stack[-1].draw(self._surface)
