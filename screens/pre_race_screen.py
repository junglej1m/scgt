import pygame
import threading
from typing import Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button
from core.base_engine import MissingContentError, RaceConfig
from core import engine_registry, event_bus


class PreRaceScreen(BaseScreen):
    """Validates content, writes race.ini, launches AC, then switches to monitor."""

    STATE_CONFIRM   = "confirm"
    STATE_LAUNCHING = "launching"
    STATE_ERROR     = "error"

    def __init__(self, config: RaceConfig, car: dict, track: dict,
                 championship: dict = None):
        super().__init__()
        self._config = config
        self._car = car
        self._track = track
        self._championship = championship
        self._state = self.STATE_CONFIRM
        self._error_lines: list = []
        self._missing_content: list = []
        self._anim_t = 0.0
        self._btn_launch: Optional[Button] = None
        self._btn_back: Optional[Button] = None
        self._engine = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._engine = engine_registry.get_engine("assetto_corsa")

        if not self._engine or not self._engine.detect():
            self._state = self.STATE_ERROR
            self._error_lines = [
                "Assetto Corsa not found.",
                "",
                "SCGT requires Assetto Corsa to be installed via Steam.",
                "Please check Options to set your AC installation path.",
            ]
            return

        try:
            self._engine.validate_content(self._config)
        except MissingContentError as e:
            self._missing_content = e.missing_items

        self._btn_launch = Button(
            rect=pygame.Rect(900, 640, 240, 46),
            label="LAUNCH RACE  ▶",
            on_click=self._launch,
            color=theme.BG_DARK, bg=theme.GOLD,
            hover_color=theme.BG_DARK,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )

        event_bus.bus.subscribe("ac_launched",  self._on_ac_launched)
        event_bus.bus.subscribe("ac_exited",    self._on_ac_exited)

    def on_exit(self) -> None:
        event_bus.bus.unsubscribe("ac_launched", self._on_ac_launched)
        event_bus.bus.unsubscribe("ac_exited",   self._on_ac_exited)

    def _launch(self) -> None:
        if self._missing_content:
            return
        self._state = self.STATE_LAUNCHING
        thread = threading.Thread(target=self._do_launch, daemon=True)
        thread.start()

    def _do_launch(self) -> None:
        try:
            self._engine.configure_race(self._config)
            self._engine.install_plugin()
            pid = self._engine.launch()
        except Exception as e:
            self._state = self.STATE_ERROR
            self._error_lines = [str(e)]

    def _on_ac_launched(self, pid: int) -> None:
        from screens.race_monitor_screen import RaceMonitorScreen
        self.replace(RaceMonitorScreen(
            pid=pid,
            engine=self._engine,
            config=self._config,
            car=self._car,
            track=self._track,
            championship=self._championship,
        ))

    def _on_ac_exited(self, pid: int) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self._state == self.STATE_CONFIRM:
                self.pop()
        if self._state == self.STATE_ERROR and event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.pop()

        if self._btn_launch:
            self._btn_launch.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)

    def update(self, dt: float) -> None:
        self._anim_t += dt

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        if self._state == self.STATE_ERROR:
            self._draw_error(surface)
            return
        if self._state == self.STATE_LAUNCHING:
            self._draw_launching(surface)
            return
        self._draw_confirm(surface)

    def _draw_confirm(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()

        hdr = fm.render("RACE SUMMARY", 32, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 20))

        panel = pygame.Rect(60, 80, w - 120, 520)
        theme.draw_panel(surface, panel, alpha=220)

        x, y = panel.x + 30, panel.y + 20

        rows = [
            ("Car",          "{} [{}]".format(self._car["display_name"], self._car["class"])),
            ("Track",        self._track["full_name"]),
            ("Laps",         str(next((s.laps for s in self._config.sessions
                                       if s.session_type == 3 and s.laps), "—"))),
            ("Grid",         "{} cars".format(self._config.total_cars)),
            ("AI Level",     "{}%".format(self._config.ai_level)),
            ("Weather",      ["Dry", "Damp", "Wet"][self._config.weather]),
        ]
        for label, value in rows:
            ls = fm.render("{}: ".format(label), 18, theme.GRAY_DIM)
            vs = fm.render(value, 18, theme.WHITE)
            surface.blit(ls, (x, y))
            surface.blit(vs, (x + 180, y))
            y += ls.get_height() + 10

        if self._missing_content:
            y += 20
            warn = fm.render("⚠ MISSING CONTENT — Cannot launch", 20, theme.AMBER, bold=True)
            surface.blit(warn, (x, y))
            y += warn.get_height() + 12
            for kind, item_id in self._missing_content:
                item_surf = fm.render(
                    "  Missing {}: {}".format(kind, item_id), 16, theme.RED
                )
                surface.blit(item_surf, (x, y))
                y += item_surf.get_height() + 4

            hint = fm.render(
                "Install the required AC mods from RaceDepartment / Overtake.gg",
                15, theme.GRAY
            )
            surface.blit(hint, (x, y + 12))

            if self._btn_launch:
                self._btn_launch.enabled = False

        if self._btn_launch:
            self._btn_launch.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)

    def _draw_launching(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        import math
        dots = "." * (int(self._anim_t * 2) % 4)
        msg = fm.render("Launching Assetto Corsa{}".format(dots), 36,
                         theme.GOLD, bold=True)
        surface.blit(msg, (w // 2 - msg.get_width() // 2, h // 2 - 40))
        hint = fm.render("SCGT will return when the race ends", 18, theme.GRAY)
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h // 2 + 20))

    def _draw_error(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        err_hdr = fm.render("ERROR", 40, theme.RED, bold=True)
        surface.blit(err_hdr, (w // 2 - err_hdr.get_width() // 2, h // 2 - 100))
        for i, line in enumerate(self._error_lines):
            ls = fm.render(line, 18, theme.WHITE)
            surface.blit(ls, (w // 2 - ls.get_width() // 2,
                               h // 2 - 40 + i * 28))
        hint = fm.render("Press ESC to go back", 16, theme.GRAY)
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 80))
