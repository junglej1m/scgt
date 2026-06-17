import math
import pygame
from typing import Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from core import event_bus


class RaceMonitorScreen(BaseScreen):
    """Shown while AC is running. Minimizes to tray and monitors for exit."""

    def __init__(self, pid: int, engine, config, car: dict, track: dict,
                 championship: dict = None):
        super().__init__()
        self._pid = pid
        self._engine = engine
        self._config = config
        self._car = car
        self._track = track
        self._championship = championship
        self._anim_t = 0.0
        self._status = "Race in progress"
        self._telemetry: Optional[dict] = None
        self._check_interval = 2.0
        self._check_timer = 0.0
        self._minimized = False

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        event_bus.bus.subscribe("ac_exited",          self._on_ac_exited)
        event_bus.bus.subscribe("ac_race_started",    self._on_race_started)
        event_bus.bus.subscribe("ac_telemetry_update", self._on_tele_update)

        try:
            pygame.display.iconify()
            self._minimized = True
        except Exception:
            pass

    def on_exit(self) -> None:
        event_bus.bus.unsubscribe("ac_exited",           self._on_ac_exited)
        event_bus.bus.unsubscribe("ac_race_started",     self._on_race_started)
        event_bus.bus.unsubscribe("ac_telemetry_update", self._on_tele_update)

    def _on_ac_exited(self, pid: int) -> None:
        self._status = "Race complete — loading results..."
        try:
            pygame.display.toggle_fullscreen()
        except Exception:
            pass
        result = self._engine.read_results()
        from screens.results_screen import ResultsScreen
        self.replace(ResultsScreen(
            result=result,
            car=self._car,
            track=self._track,
            config=self._config,
            championship=self._championship,
        ))

    def _on_race_started(self, telemetry: dict) -> None:
        self._status = "On track"

    def _on_tele_update(self, telemetry: dict) -> None:
        self._telemetry = telemetry

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pass

    def update(self, dt: float) -> None:
        self._anim_t += dt
        self._check_timer += dt
        if self._check_timer >= self._check_interval:
            self._check_timer = 0.0
            if not self._engine.is_running(self._pid):
                self._on_ac_exited(self._pid)

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        spinner_chars = ["◐", "◓", "◑", "◒"]
        spin = spinner_chars[int(self._anim_t * 4) % 4]
        status_surf = fm.render(
            "{} {}".format(spin, self._status),
            32, theme.GOLD, bold=True
        )
        surface.blit(status_surf, (w // 2 - status_surf.get_width() // 2, h // 2 - 60))

        race_info = fm.render(
            "{}  ·  {}".format(self._car["display_name"], self._track["display_name"]),
            20, theme.SILVER
        )
        surface.blit(race_info, (w // 2 - race_info.get_width() // 2, h // 2))

        if self._telemetry:
            lap = self._telemetry.get("current_lap", 0)
            total = self._telemetry.get("total_laps", 0)
            pos = self._telemetry.get("position", 0)
            lap_surf = fm.render(
                "LAP {}/{}   POS {}".format(lap, total, pos),
                24, theme.WHITE
            )
            surface.blit(lap_surf, (w // 2 - lap_surf.get_width() // 2, h // 2 + 40))

        hint = fm.render("Switch to Assetto Corsa to race  |  This window will restore when the race ends",
                          15, theme.GRAY_DIM)
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 40))
