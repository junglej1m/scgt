import pygame


class FadeTransition:
    """Fade to black, then fade in."""

    def __init__(self, duration: float = 0.4):
        self._duration = duration
        self._elapsed = 0.0
        self._phase = "out"
        self._done = False
        self._callback = None

    def start(self, on_midpoint=None) -> None:
        self._elapsed = 0.0
        self._phase = "out"
        self._done = False
        self._callback = on_midpoint

    @property
    def done(self) -> bool:
        return self._done

    def update(self, dt: float) -> None:
        if self._done:
            return
        half = self._duration / 2
        self._elapsed += dt
        if self._phase == "out" and self._elapsed >= half:
            self._phase = "in"
            self._elapsed -= half
            if self._callback:
                self._callback()
        if self._phase == "in" and self._elapsed >= half:
            self._done = True

    def draw(self, surface: pygame.Surface) -> None:
        if self._done:
            return
        half = self._duration / 2
        if self._phase == "out":
            alpha = int(255 * min(1.0, self._elapsed / half))
        else:
            alpha = int(255 * (1.0 - min(1.0, self._elapsed / half)))
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        surface.blit(overlay, (0, 0))
