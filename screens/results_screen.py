import pygame
from typing import Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button
from core import roster
from core.base_engine import RaceResult
from core.championship import ChampionshipManager
from engines.ac.result_reader import format_lap_time


class ResultsScreen(BaseScreen):
    def __init__(self, result: Optional[RaceResult], car: dict,
                 track: dict, config, championship: dict = None):
        super().__init__()
        self._result = result
        self._car = car
        self._track = track
        self._config = config
        self._championship = championship
        self._class_map = roster.class_by_ac_model()
        self._recorded_round = None     # RoundRecord captured after scoring
        self._btn_menu: Optional[Button] = None
        self._btn_next: Optional[Button] = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        # Score the race into the championship exactly once.
        if self._championship and self._result and self._result.results:
            self._record_championship()

        self._btn_menu = Button(
            rect=pygame.Rect(60, 660, 220, 42),
            label="◀  MAIN MENU",
            on_click=self._to_menu,
        )
        if self._championship:
            self._btn_next = Button(
                rect=pygame.Rect(1000, 660, 220, 42),
                label="CONTINUE  ▶",
                on_click=self._to_hub,
                color=theme.BG_DARK, bg=theme.GOLD,
            )
        else:
            self._btn_next = Button(
                rect=pygame.Rect(1000, 660, 220, 42),
                label="RACE AGAIN  ▶",
                on_click=self._race_again,
                color=theme.BG_DARK, bg=theme.GOLD,
            )

    def _record_championship(self) -> None:
        cid = self._championship["championship_id"]
        slot = self._championship.get("slot", 0)
        round_index = self._championship.get("round_index")
        mgr = ChampionshipManager()
        if not mgr.load(cid, slot):
            return
        # Only record if this round hasn't already been scored (guards against
        # re-entry / double counting).
        if round_index is not None and mgr.state.current_round != round_index:
            self._recorded_round = next(
                (r for r in mgr.state.completed_rounds
                 if r.round_index == round_index), None)
            return
        mgr.record_result(self._result, slot)
        if mgr.state.completed_rounds:
            self._recorded_round = mgr.state.completed_rounds[-1]

    def _to_menu(self) -> None:
        from screens.main_menu_screen import MainMenuScreen
        self.clear_and_push(MainMenuScreen())

    def _to_hub(self) -> None:
        cid = self._championship["championship_id"]
        slot = self._championship.get("slot", 0)
        mgr = ChampionshipManager()
        if mgr.load(cid, slot):
            from screens.championship_hub_screen import ChampionshipHubScreen
            self.clear_and_push(ChampionshipHubScreen(mgr, slot=slot))
        else:
            self._to_menu()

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
        if self._btn_next:
            self._btn_next.handle_event(event)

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
            if self._btn_next:
                self._btn_next.draw(surface)
            return

        self._draw_championship_banner(surface)
        self._draw_results_table(surface)

        if self._btn_menu:
            self._btn_menu.draw(surface)
        if self._btn_next:
            self._btn_next.draw(surface)

    def _draw_championship_banner(self, surface: pygame.Surface) -> None:
        if not self._recorded_round:
            return
        r = self._recorded_round
        w = surface.get_width()
        if r.player_position == 1:
            txt = "CLASS WIN!  {}  ·  +{} pts".format(r.player_class, r.player_points)
            col = theme.GOLD
        elif r.player_position:
            txt = "{}  ·  P{} in class  ·  +{} pts".format(
                r.player_class, r.player_position, r.player_points)
            col = theme.SILVER
        else:
            txt = "Did not finish"
            col = theme.GRAY
        bs = fm.render(txt, 22, col, bold=True)
        surface.blit(bs, (w // 2 - bs.get_width() // 2, 108))

    def _draw_results_table(self, surface: pygame.Surface) -> None:
        w = surface.get_width()
        table_rect = pygame.Rect(60, 150, w - 120, 480)
        theme.draw_panel(surface, table_rect, alpha=210)

        headers = ["POS", "CLS", "DRIVER", "CAR", "BEST LAP", "TOTAL TIME", "LAPS"]
        col_x = [table_rect.x + 12, table_rect.x + 64, table_rect.x + 120,
                 table_rect.x + 330, table_rect.x + 520,
                 table_rect.x + 670, table_rect.x + 820]

        y = table_rect.y + 10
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
            cls = self._class_map.get(dr.car_model, "")

            cells = [
                str(dr.position),
                cls,
                dr.driver_name[:24],
                dr.car_model[:22],
                format_lap_time(dr.best_lap_ms),
                format_lap_time(dr.total_time_ms),
                str(dr.laps_completed),
            ]
            for i, cell in enumerate(cells):
                color = theme.class_color(cls) if i == 1 and cls else row_color
                cs = fm.render(cell, 15, color, bold=is_player)
                surface.blit(cs, (col_x[i], y))
            y += ROW_H
