import json
import os
import pygame
from typing import List, Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui import sfx
from ui.widgets import TabBar, Button
from core import asset_loader, roster, settings


def _load_classes() -> List[dict]:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "data", "car_classes.json"), encoding="utf-8") as f:
        return json.load(f)


CLASSES = ["P1", "GT1", "GT2", "GTS", "GTU"]


class CarSelectScreen(BaseScreen):
    def __init__(self, mode: str = "quick_race", championship_data: dict = None):
        super().__init__()
        self._mode = mode
        self._champ_data = championship_data
        self._all_cars: List[dict] = []
        self._classes: List[dict] = []
        self._filtered: List[dict] = []
        self._selected_class = 0
        self._selected_car = 0
        self._tabs: Optional[TabBar] = None
        self._btn_select: Optional[Button] = None
        self._btn_back: Optional[Button] = None
        self._btn_year_prev: Optional[Button] = None
        self._btn_year_next: Optional[Button] = None
        self._season_year = settings.SEASON_MAX_YEAR
        self._scroll_offset = 0

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._all_cars = roster.load_cars()
        self._classes = _load_classes()
        self._season_year = settings.get("season_year", settings.SEASON_MAX_YEAR)
        self._apply_filter()

        self._tabs = TabBar(
            tabs=CLASSES,
            rect=pygame.Rect(0, 60, 1280, 46),
            on_change=self._on_class_change,
        )
        self._btn_select = Button(
            rect=pygame.Rect(900, 640, 220, 46),
            label="SELECT CAR  ▶",
            on_click=self._select_car,
            color=theme.BG_DARK,
            bg=theme.GOLD,
            hover_color=theme.BG_DARK,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )
        # In championship mode the season year is fixed by the championship,
        # so the year stepper is hidden.
        if self._mode != "championship":
            self._btn_year_prev = Button(
                rect=pygame.Rect(900, 16, 36, 32),
                label="◀",
                font_size=18,
                on_click=self._prev_year,
            )
            self._btn_year_next = Button(
                rect=pygame.Rect(1184, 16, 36, 32),
                label="▶",
                font_size=18,
                on_click=self._next_year,
            )

    def _apply_filter(self) -> None:
        cls = CLASSES[self._selected_class]
        in_season = roster.cars_for_year(self._all_cars, self._season_year)
        self._filtered = [c for c in in_season if c["class"] == cls]
        self._selected_car = 0
        self._scroll_offset = 0

    def _prev_year(self) -> None:
        if self._season_year > settings.SEASON_MIN_YEAR:
            self._season_year -= 1
            settings.set("season_year", self._season_year)
            self._apply_filter()

    def _next_year(self) -> None:
        if self._season_year < settings.SEASON_MAX_YEAR:
            self._season_year += 1
            settings.set("season_year", self._season_year)
            self._apply_filter()

    def _on_class_change(self, idx: int) -> None:
        self._selected_class = idx
        self._apply_filter()

    def _select_car(self) -> None:
        if not self._filtered:
            return
        car = self._filtered[self._selected_car]

        # Championship: create the season and drop into the hub. The hub owns
        # the calendar (track/laps/classes), so there is no free track pick.
        if self._mode == "championship" and self._champ_data:
            from core.championship import ChampionshipManager
            from screens.championship_hub_screen import ChampionshipHubScreen
            mgr = ChampionshipManager()
            mgr.start_new(
                self._champ_data["championship_id"],
                car["id"],
                settings.get("player_name", "Player"),
                season_year=self._season_year,
                slot=0,
            )
            self.push(ChampionshipHubScreen(mgr, slot=0))
            return

        from screens.track_select_screen import TrackSelectScreen
        self.push(TrackSelectScreen(
            selected_car=car,
            mode=self._mode,
            championship_data=self._champ_data,
        ))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pop()
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._selected_car = max(0, self._selected_car - 1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._selected_car = min(len(self._filtered) - 1,
                                         self._selected_car + 1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._select_car()

        if self._tabs:
            self._tabs.handle_event(event)
        if self._btn_select:
            self._btn_select.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)
        if self._btn_year_prev:
            self._btn_year_prev.handle_event(event)
        if self._btn_year_next:
            self._btn_year_next.handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                LIST_X, LIST_Y = 60, 120
                for i, car in enumerate(self._filtered):
                    ir = pygame.Rect(LIST_X, LIST_Y + i * 60, 340, 56)
                    if ir.collidepoint(event.pos):
                        self._selected_car = i

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("SELECT YOUR CAR", 32, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))

        year_surf = fm.render("SEASON {}".format(self._season_year), 20,
                               theme.WHITE, bold=True)
        surface.blit(year_surf, (1060 - year_surf.get_width() // 2, 16))

        if self._tabs:
            self._tabs.draw(surface)

        self._draw_car_list(surface)
        self._draw_car_details(surface)

        if self._btn_select:
            self._btn_select.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)
        if self._btn_year_prev:
            self._btn_year_prev.draw(surface)
        if self._btn_year_next:
            self._btn_year_next.draw(surface)

    def _draw_car_list(self, surface: pygame.Surface) -> None:
        LIST_X, LIST_Y = 60, 120
        ITEM_H = 60

        cls_color = theme.class_color(CLASSES[self._selected_class])

        for i, car in enumerate(self._filtered):
            ir = pygame.Rect(LIST_X, LIST_Y + i * ITEM_H, 360, ITEM_H - 4)
            is_sel = (i == self._selected_car)
            bg = theme.ACCENT_DIM if is_sel else theme.BG_PANEL
            pygame.draw.rect(surface, bg, ir)

            badge_rect = pygame.Rect(ir.x, ir.y, 6, ir.height)
            pygame.draw.rect(surface, cls_color, badge_rect)

            pygame.draw.rect(surface, theme.GOLD if is_sel else theme.BORDER, ir, 1)

            name_surf = fm.render(car["display_name"], 20,
                                   theme.GOLD if is_sel else theme.WHITE, bold=is_sel)
            surface.blit(name_surf, (ir.x + 16, ir.y + 8))

            mfr_surf = fm.render(
                "{} · {}".format(car["manufacturer"], car["year"]),
                14, theme.GRAY
            )
            surface.blit(mfr_surf, (ir.x + 16, ir.y + 32))

            if car.get("starter"):
                star = fm.render("★", 16, theme.GOLD)
                surface.blit(star, (ir.right - 26, ir.y + 8))

    def _draw_car_details(self, surface: pygame.Surface) -> None:
        if not self._filtered:
            return
        car = self._filtered[self._selected_car]
        specs = car.get("specs", {})
        panel = pygame.Rect(460, 120, 760, 480)
        theme.draw_panel(surface, panel, alpha=230)

        y = panel.y + 20
        x = panel.x + 24

        name = fm.render(car["display_name"], 36, theme.GOLD,
                          bold=True, shadow=True, shadow_offset=2)
        surface.blit(name, (x, y))
        y += name.get_height() + 4

        mfr = fm.render(
            "{}  ·  {}  ·  {}".format(car["manufacturer"], car["year"], car["class"]),
            18, theme.SILVER
        )
        surface.blit(mfr, (x, y))
        y += mfr.get_height() + 12

        pygame.draw.line(surface, theme.GOLD, (x, y), (panel.right - 24, y), 1)
        y += 14

        desc = _wrap_text(car.get("description", ""), 38)
        for line in desc:
            ls = fm.render(line, 16, theme.GRAY)
            surface.blit(ls, (x, y))
            y += ls.get_height() + 3
        y += 12

        stat_items = [
            ("POWER",    specs.get("power_hp", 0),     500, "hp"),
            ("DOWNFORCE",specs.get("downforce", 50),   100, "%"),
            ("HANDLING", specs.get("handling", 50),    100, "%"),
            ("BRAKING",  specs.get("braking", 50),     100, "%"),
        ]
        cls_col = theme.class_color(car["class"])
        for label, val, max_val, unit in stat_items:
            lbl = fm.render(label, 14, theme.GRAY_DIM)
            surface.blit(lbl, (x, y))
            bar_rect = pygame.Rect(x + 120, y + 2, 300, 14)
            theme.draw_stat_bar(surface, bar_rect, val / max_val * 100, cls_col)
            val_lbl = fm.render("{} {}".format(int(val), unit), 14, theme.WHITE)
            surface.blit(val_lbl, (bar_rect.right + 10, y))
            y += 26

        y += 8
        eng = fm.render("Engine: {}".format(specs.get("engine", "—")), 15, theme.SILVER)
        surface.blit(eng, (x, y))
        y += eng.get_height() + 4
        drv = fm.render("Drivetrain: {}  ·  Top Speed: {} km/h".format(
            specs.get("drivetrain", "—"), specs.get("top_speed_kph", "—")), 15, theme.SILVER)
        surface.blit(drv, (x, y))
        y += drv.get_height() + 4
        accel = specs.get("accel_0_100s")
        ptw = specs.get("power_to_weight")
        if accel is not None and ptw is not None:
            perf = fm.render("0-100 km/h: {:.1f}s  ·  {:.0f} hp/tonne".format(
                accel, ptw), 15, theme.SILVER)
            surface.blit(perf, (x, y))

        cls_badge = fm.render(car["class"], 20, theme.BG_DARK, bold=True)
        badge_bg = pygame.Rect(panel.right - 80, panel.y + 20, 60, 34)
        pygame.draw.rect(surface, cls_col, badge_bg)
        surface.blit(cls_badge, (badge_bg.centerx - cls_badge.get_width() // 2,
                                  badge_bg.centery - cls_badge.get_height() // 2))


def _wrap_text(text: str, chars_per_line: int) -> List[str]:
    words = text.split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 <= chars_per_line:
            current = current + " " + word if current else word
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines
