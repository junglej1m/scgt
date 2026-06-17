import pygame
from typing import Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button
from core.base_engine import RaceResult
from engines.ac.result_reader import format_lap_time


class ResultsScreen(BaseScreen):
    def __init__(self, result: Optional[RaceResult], car: dict,
                 track: dict, config):
        super().__init__()
        self._result = result
        self._car = car
        self._track = track
        self._config = config
        self._btn_menu: Optional[Button] = None
        self._btn_again: Optional[Button] = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._btn_menu = Button(
            rect=pygame.Rect(60, 660, 220, 42),
            label="◀  MAIN MENU",
            on_click=self._to_menu,
        )
        self._btn_again = Button(
            rect=pygame.Rect(1000, 660, 220, 42),
            label="RACE AGAIN  ▶",
            on_click=self._race_again,
            color=theme.BG_DARK, bg=theme.GOLD,
        )

    def _to_menu(self) -> None:
        from screens.main_menu_screen import MainMenuScreen
        self.clear_and_push(MainMenuScreen())

    def _race_again(self) -> None:
        from screens.race_config_screen import RaceConfigScreen
        self.clear_and_push(RaceConfigScreen(
            selected_car=self._car,
            selected_track=self._track,
        ))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._to_menu()
        if self._btn_menu:
            self._btn_menu.handle_event(event)
        if self._btn_again:
            self._btn_again.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("RACE RESULTS", 36, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (w // 2 - hdr.get_width() // 2, 14))

        sub = fm.render(
            "{}  ·  {}".format(
                self._car["display_name"], self._track["display_name"]
            ), 18, theme.SILVER
        )
        surface.blit(sub, (w // 2 - sub.get_width() // 2, 62))

        pygame.draw.line(surface, theme.GOLD, (60, 96), (w - 60, 96), 1)

        if not self._result or not self._result.results:
            msg = fm.render("No results available — race may have ended early.", 22, theme.GRAY)
            surface.blit(msg, (w // 2 - msg.get_width() // 2, h // 2))
            if self._btn_menu:
                self._btn_menu.draw(surface)
            return

        self._draw_podium(surface)
        self._draw_results_table(surface)

        if self._btn_menu:
            self._btn_menu.draw(surface)
        if self._btn_again:
            self._btn_again.draw(surface)

    def _draw_podium(self, surface: pygame.Surface) -> None:
        w = surface.get_width()
        results = self._result.results
        medals = [(theme.GOLD, "1ST"), (theme.SILVER, "2ND"), (theme.CLASS_GTS, "3RD")]
        pod_x = [w // 2 - 180, w // 2, w // 2 + 180]
        order = [1, 0, 2]
        heights = [110, 80, 60]
        base_y = 220

        for rank in range(min(3, len(results))):
            dr = results[rank]
            col, pos_label = medals[rank]
            ox = pod_x[order[rank]]
            oy = base_y + (heights[0] - heights[order[rank]])

            box = pygame.Rect(ox - 90, oy, 180, heights[order[rank]])
            pygame.draw.rect(surface, col, box)
            pygame.draw.rect(surface, theme.BG_DARK, box, 2)

            pos_s = fm.render(pos_label, 18, theme.BG_DARK, bold=True)
            surface.blit(pos_s, (box.centerx - pos_s.get_width() // 2, box.y + 6))

            name_s = fm.render(dr.driver_name, 14, theme.BG_DARK)
            surface.blit(name_s, (box.centerx - name_s.get_width() // 2, box.y + 32))

            if dr.best_lap_ms > 0:
                lap_s = fm.render(format_lap_time(dr.best_lap_ms), 12, theme.BG_DARK)
                surface.blit(lap_s, (box.centerx - lap_s.get_width() // 2, box.y + 54))

    def _draw_results_table(self, surface: pygame.Surface) -> None:
        w = surface.get_width()
        table_rect = pygame.Rect(60, 340, w - 120, 300)
        theme.draw_panel(surface, table_rect, alpha=210)

        headers = ["POS", "DRIVER", "CAR", "BEST LAP", "TOTAL TIME", "LAPS"]
        col_x = [table_rect.x + 10, table_rect.x + 60,
                 table_rect.x + 240, table_rect.x + 420,
                 table_rect.x + 560, table_rect.x + 700]

        y = table_rect.y + 8
        for i, hdr in enumerate(headers):
            hs = fm.render(hdr, 14, theme.GRAY_DIM)
            surface.blit(hs, (col_x[i], y))
        y += 24

        pygame.draw.line(surface, theme.BORDER,
                         (table_rect.x + 4, y), (table_rect.right - 4, y), 1)
        y += 6

        ROW_H = 24
        player_result = self._result.player_result
        max_rows = min(len(self._result.results), int((table_rect.bottom - y) // ROW_H))

        for dr in self._result.results[:max_rows]:
            is_player = dr.is_player or (player_result and dr.driver_name == player_result.driver_name)
            row_color = theme.GOLD if is_player else theme.WHITE

            cells = [
                str(dr.position),
                dr.driver_name,
                dr.car_model[:20],
                format_lap_time(dr.best_lap_ms),
                format_lap_time(dr.total_time_ms),
                str(dr.laps_completed),
            ]
            for i, cell in enumerate(cells):
                cs = fm.render(cell, 15, row_color, bold=is_player)
                surface.blit(cs, (col_x[i], y))
            y += ROW_H
