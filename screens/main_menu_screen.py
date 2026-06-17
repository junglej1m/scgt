import pygame

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import MenuList, MenuItem


class MainMenuScreen(BaseScreen):
    def __init__(self):
        super().__init__()
        self._menu = None
        self._bg_offset = 0.0

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._menu = MenuList(
            items=[
                MenuItem("QUICK RACE",      on_select=self._quick_race,     sublabel="Single race at any track"),
                MenuItem("CHAMPIONSHIP",    on_select=self._championship,   sublabel="Full season campaign"),
                MenuItem("TIME TRIAL",      on_select=self._time_trial,     sublabel="Beat the clock"),
                MenuItem("OPTIONS",         on_select=self._options,        sublabel="Settings & AC path"),
                MenuItem("QUIT",            on_select=self._quit),
            ],
            rect=pygame.Rect(60, 220, 420, 300),
            item_height=56,
            font_size=28,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._quit()
        if self._menu:
            self._menu.handle_event(event)

    def update(self, dt: float) -> None:
        self._bg_offset += dt * 8
        if self._menu:
            self._menu.update(dt)

    def _quick_race(self) -> None:
        from screens.car_select_screen import CarSelectScreen
        self.push(CarSelectScreen(mode="quick_race"))

    def _championship(self) -> None:
        from screens.championship_screen import ChampionshipScreen
        self.push(ChampionshipScreen())

    def _time_trial(self) -> None:
        from screens.car_select_screen import CarSelectScreen
        self.push(CarSelectScreen(mode="time_trial"))

    def _options(self) -> None:
        from screens.options_screen import OptionsScreen
        self.push(OptionsScreen())

    def _quit(self) -> None:
        pygame.event.post(pygame.event.Event(pygame.QUIT))

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        _draw_grid_lines(surface, self._bg_offset, w, h)

        title = fm.render("SPORTS CAR GT", 64, theme.GOLD,
                          bold=True, shadow=True, shadow_offset=3)
        surface.blit(title, (60, 80))

        sub = fm.render("GT CHAMPIONSHIP SERIES", 22, theme.SILVER)
        surface.blit(sub, (62, 158))

        sep_y = 200
        pygame.draw.line(surface, theme.GOLD, (60, sep_y), (480, sep_y), 1)

        if self._menu:
            self._menu.draw(surface)

        ver = fm.render("v1.0  |  Powered by Assetto Corsa", 13, theme.GRAY_DIM)
        surface.blit(ver, (w - ver.get_width() - 16, h - 28))


def _draw_grid_lines(surface: pygame.Surface, offset: float, w: int, h: int) -> None:
    grid_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    spacing = 80
    alpha = 18
    for x in range(0, w + spacing, spacing):
        x_pos = int((x + offset) % (w + spacing)) - spacing
        pygame.draw.line(grid_surf, (*theme.BORDER, alpha), (x_pos, 0), (x_pos, h))
    for y in range(0, h + spacing, spacing):
        pygame.draw.line(grid_surf, (*theme.BORDER, alpha), (0, y), (w, y))
    surface.blit(grid_surf, (0, 0))
