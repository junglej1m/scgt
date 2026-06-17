import math
import pygame

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from core import asset_loader


class IntroScreen(BaseScreen):
    DURATION = 3.5

    def __init__(self):
        super().__init__()
        self._elapsed = 0.0
        self._logo = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._logo = asset_loader.image("logo_scgt.png")

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self._go_to_menu()

    def update(self, dt: float) -> None:
        self._elapsed += dt
        if self._elapsed >= self.DURATION:
            self._go_to_menu()

    def _go_to_menu(self) -> None:
        from screens.main_menu_screen import MainMenuScreen
        self.replace(MainMenuScreen())

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(theme.BG_DARK)
        w, h = surface.get_size()
        t = self._elapsed / self.DURATION

        alpha = int(255 * min(1.0, t * 4) * (1.0 - max(0.0, (t - 0.75) * 4)))
        alpha = max(0, min(255, alpha))

        if self._logo:
            logo = self._logo
            scale = 0.6 + 0.4 * min(1.0, t * 2)
            new_w = int(logo.get_width() * scale)
            new_h = int(logo.get_height() * scale)
            new_w = min(new_w, w - 80)
            scaled = pygame.transform.smoothscale(logo, (new_w, new_h))
            scaled.set_alpha(alpha)
            surface.blit(scaled, (w // 2 - new_w // 2, h // 2 - new_h // 2))
        else:
            title = fm.render("SPORTS CAR GT", 80, theme.GOLD,
                              bold=True, shadow=True, shadow_offset=3)
            title.set_alpha(alpha)
            surface.blit(title, (w // 2 - title.get_width() // 2,
                                  h // 2 - title.get_height() // 2 - 20))

            sub = fm.render("GT CHAMPIONSHIP SERIES", 28, theme.SILVER)
            sub.set_alpha(alpha)
            surface.blit(sub, (w // 2 - sub.get_width() // 2,
                                h // 2 + 60))

        if t > 0.7:
            hint_alpha = int(255 * min(1.0, (t - 0.7) * 5))
            pulse = abs(math.sin(self._elapsed * 3.0))
            hint_alpha = int(hint_alpha * (0.4 + 0.6 * pulse))
            hint = fm.render("PRESS ANY KEY TO CONTINUE", 18, theme.GRAY)
            hint.set_alpha(hint_alpha)
            surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 60))
