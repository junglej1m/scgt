import json
import os
import random
import pygame
from typing import List, Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button, Slider
from core.base_engine import CarEntry, RaceConfig, SessionDef


def _load_ai_drivers() -> List[dict]:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(here, "data", "ai_drivers.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


WEATHER_LABELS = ["Dry", "Damp", "Wet"]
TIME_LABELS = ["Dawn (6h)", "Morning (9h)", "Midday (12h)",
               "Afternoon (15h)", "Dusk (18h)", "Night (21h)"]
TIME_HOURS  = [6, 9, 12, 15, 18, 21]


class RaceConfigScreen(BaseScreen):
    def __init__(self, selected_car: dict, selected_track: dict,
                 mode: str = "quick_race", championship_data: dict = None):
        super().__init__()
        self._car = selected_car
        self._track = selected_track
        self._mode = mode
        self._champ_data = championship_data

        laps_default = selected_track.get("laps_default", 10)
        self._laps = laps_default
        self._ai_count = 15
        self._ai_level = 90
        self._weather_idx = 0
        self._time_idx = 2
        self._include_qualify = False

        self._sliders: List[Slider] = []
        self._btn_race: Optional[Button] = None
        self._btn_back: Optional[Button] = None
        self._focus = 0

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._sliders = [
            Slider(rect=pygame.Rect(460, 200, 360, 30),
                   min_val=3, max_val=30, value=self._laps, step=1,
                   label="LAPS",
                   on_change=lambda v: setattr(self, "_laps", int(v))),
            Slider(rect=pygame.Rect(460, 280, 360, 30),
                   min_val=1, max_val=25, value=self._ai_count, step=1,
                   label="OPPONENTS",
                   on_change=lambda v: setattr(self, "_ai_count", int(v))),
            Slider(rect=pygame.Rect(460, 360, 360, 30),
                   min_val=50, max_val=100, value=self._ai_level, step=5,
                   label="AI DIFFICULTY",
                   on_change=lambda v: setattr(self, "_ai_level", int(v))),
        ]
        self._btn_race = Button(
            rect=pygame.Rect(900, 640, 220, 46),
            label="GO RACING  ▶",
            on_click=self._start_race,
            color=theme.BG_DARK, bg=theme.GOLD,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pop()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._start_race()
            elif event.key == pygame.K_LEFT:
                if self._weather_idx > 0:
                    self._weather_idx -= 1
            elif event.key == pygame.K_RIGHT:
                if self._weather_idx < len(WEATHER_LABELS) - 1:
                    self._weather_idx += 1
            elif event.key == pygame.K_COMMA:
                if self._time_idx > 0:
                    self._time_idx -= 1
            elif event.key == pygame.K_PERIOD:
                if self._time_idx < len(TIME_LABELS) - 1:
                    self._time_idx += 1
            elif event.key == pygame.K_q:
                self._include_qualify = not self._include_qualify

        for s in self._sliders:
            s.handle_event(event)
        if self._btn_race:
            self._btn_race.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    def _start_race(self) -> None:
        config = self._build_config()
        from screens.pre_race_screen import PreRaceScreen
        self.push(PreRaceScreen(config=config, car=self._car, track=self._track))

    def _build_config(self) -> RaceConfig:
        from core import roster, settings
        player_name = settings.get("player_name", "Player")
        player_bop = self._car.get("bop", {})

        player_car = CarEntry(
            model=self._car["ac_model"],
            skin=self._car.get("ac_skin", "default"),
            driver_name=player_name,
            is_player=True,
            ballast=player_bop.get("ballast_kg", 0),
            restrictor=player_bop.get("restrictor_pct", 0),
        )

        car_class = self._car["class"]
        season_year = settings.get("season_year")
        class_cars = [c for c in roster.cars_for_year(roster.load_cars(), season_year)
                      if c["class"] == car_class]
        if not class_cars:
            class_cars = [self._car]

        ai_drivers = _load_ai_drivers()
        class_drivers = [d for d in ai_drivers if d.get("class") == car_class]
        if len(class_drivers) < self._ai_count:
            class_drivers = ai_drivers
        random.shuffle(class_drivers)

        ai_cars = []
        for i in range(min(self._ai_count, len(class_drivers))):
            d = class_drivers[i]
            car = random.choice(class_cars)
            car_bop = car.get("bop", {})
            ai_cars.append(CarEntry(
                model=car["ac_model"],
                skin="default",
                driver_name=d["name"],
                ai_level=max(50, min(100, self._ai_level + random.randint(-5, 5))),
                team=d.get("team", ""),
                ballast=car_bop.get("ballast_kg", 0),
                restrictor=car_bop.get("restrictor_pct", 0),
            ))

        sessions: List[SessionDef] = []
        if self._include_qualify:
            sessions.append(SessionDef("Qualifying", session_type=2, duration_minutes=15))
        sessions.append(SessionDef("Race", session_type=3, laps=self._laps))

        return RaceConfig(
            track_id=self._track["id"],
            track_ac_id=self._track["ac_track"],
            track_ac_config=self._track.get("ac_config", ""),
            player_car=player_car,
            ai_cars=ai_cars,
            sessions=sessions,
            ai_level=self._ai_level,
            weather=self._weather_idx,
            time_of_day=TIME_HOURS[self._time_idx],
        )

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("RACE OPTIONS", 32, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))

        summary = fm.render(
            "{}  ▶  {}".format(self._car["display_name"], self._track["display_name"]),
            18, theme.SILVER
        )
        surface.blit(summary, (60, 60))
        pygame.draw.line(surface, theme.GOLD, (60, 92), (600, 92), 1)

        self._draw_options(surface)

        for s in self._sliders:
            s.draw(surface)

        if self._btn_race:
            self._btn_race.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)

    def _draw_options(self, surface: pygame.Surface) -> None:
        OX = 60

        y = 110
        label = fm.render("AI DIFFICULTY GUIDE", 14, theme.GRAY_DIM)
        surface.blit(label, (OX, y))
        guide = {50: "Amateur", 70: "Club", 85: "Pro", 95: "Expert", 100: "Legend"}
        nearest = min(guide.keys(), key=lambda k: abs(k - self._ai_level))
        val_surf = fm.render("{} — {}".format(self._ai_level, guide[nearest]),
                              16, theme.WHITE)
        surface.blit(val_surf, (OX, y + 18))

        y = 440
        label = fm.render("WEATHER", 14, theme.GRAY_DIM)
        surface.blit(label, (OX, y))
        for i, wl in enumerate(WEATHER_LABELS):
            rect = pygame.Rect(OX + i * 120, y + 22, 112, 38)
            bg = theme.ACCENT_DIM if i == self._weather_idx else theme.BG_PANEL
            pygame.draw.rect(surface, bg, rect)
            border = theme.GOLD if i == self._weather_idx else theme.BORDER
            pygame.draw.rect(surface, border, rect, 1)
            ws = fm.render(wl, 17, theme.GOLD if i == self._weather_idx else theme.WHITE)
            surface.blit(ws, (rect.centerx - ws.get_width() // 2,
                               rect.centery - ws.get_height() // 2))

        y = 520
        label = fm.render("TIME OF DAY", 14, theme.GRAY_DIM)
        surface.blit(label, (OX, y))
        for i, tl in enumerate(TIME_LABELS):
            rect = pygame.Rect(OX + i * 130, y + 22, 122, 38)
            bg = theme.ACCENT_DIM if i == self._time_idx else theme.BG_PANEL
            pygame.draw.rect(surface, bg, rect)
            border = theme.GOLD if i == self._time_idx else theme.BORDER
            pygame.draw.rect(surface, border, rect, 1)
            ts = fm.render(tl, 14, theme.GOLD if i == self._time_idx else theme.WHITE)
            surface.blit(ts, (rect.centerx - ts.get_width() // 2,
                               rect.centery - ts.get_height() // 2))

        y = 600
        qual_label = fm.render(
            "[Q] Qualifying session: {}".format("ON" if self._include_qualify else "OFF"),
            16, theme.SILVER
        )
        surface.blit(qual_label, (OX, y))
