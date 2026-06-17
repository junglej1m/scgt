"""Season hub for an in-progress championship.

This is the screen that turns the (previously dead) championship data layer
into an actual campaign: it shows the round calendar, the live per-class
standings, and races the next round through the normal AC pipeline,
recording the result and advancing the season on the way back.
"""
import pygame
from typing import List, Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button, TabBar
from core import content, grid, roster
from core.base_engine import RaceConfig, SessionDef
from core.championship import ChampionshipManager


class ChampionshipHubScreen(BaseScreen):
    def __init__(self, manager: ChampionshipManager, slot: int = 0):
        super().__init__()
        self._mgr = manager
        self._slot = slot
        self._cdef = manager.championship_def(manager.state.championship_id)
        self._cars = roster.load_cars()
        self._tracks = {t["id"]: t for t in roster.load_tracks()}
        self._car = next(
            (c for c in self._cars if c["id"] == manager.state.player_car_id), None)
        self._class_tabs: Optional[TabBar] = None
        self._classes: List[str] = []
        self._sel_class = 0
        self._btn_race: Optional[Button] = None
        self._btn_menu: Optional[Button] = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        # Reload from disk so standings reflect the most recent round.
        self._mgr.load(self._mgr.state.championship_id, self._slot)
        by_class = self._mgr.standings_by_class()
        # Show classes that race in this championship, player's class first.
        round_classes = []
        for rnd in self._mgr.rounds():
            for c in rnd.get("classes", []):
                if c not in round_classes:
                    round_classes.append(c)
        pcls = self._mgr.player_class()
        if pcls in round_classes:
            round_classes.remove(pcls)
            round_classes.insert(0, pcls)
        self._classes = round_classes or list(by_class.keys()) or [pcls]

        self._class_tabs = TabBar(
            tabs=self._classes,
            rect=pygame.Rect(620, 150, 620, 40),
            on_change=self._on_class_change,
        )

        finished = self._mgr.state.finished
        self._btn_race = Button(
            rect=pygame.Rect(900, 650, 300, 48),
            label="SEASON COMPLETE" if finished else "RACE NEXT ROUND  ▶",
            on_click=self._race_round,
            color=theme.BG_DARK, bg=theme.GOLD,
        )
        self._btn_race.enabled = not finished
        self._btn_menu = Button(
            rect=pygame.Rect(60, 650, 200, 48),
            label="◀  MAIN MENU",
            on_click=self._to_menu,
        )

    def _on_class_change(self, idx: int) -> None:
        self._sel_class = idx

    def _to_menu(self) -> None:
        from screens.main_menu_screen import MainMenuScreen
        self.clear_and_push(MainMenuScreen())

    # ── Build & launch the next round ─────────────────────────────────────────
    def _build_round_config(self):
        """Build (RaceConfig, track) for the current round, or (None, None)."""
        if self._mgr.state.finished or not self._car:
            return None, None
        rnd = self._mgr.current_round_def()
        if not rnd:
            return None, None
        track = self._tracks.get(rnd["track_id"])
        if not track:
            return None, None

        classes = rnd.get("classes", [self._car["class"]])
        grid_size = self._cdef.get("grid_size", 16)
        ai_level = self._cdef.get("ai_level", 90)

        player_entry, ai_cars = grid.build_field(
            player_car=self._car,
            season_year=self._mgr.state.season_year,
            classes=classes,
            grid_size=grid_size,
            player_name=self._mgr.state.player_name,
            ai_level=ai_level,
            all_cars=self._cars,
            available_models=content.installed_models(),
        )

        config = RaceConfig(
            track_id=track["id"],
            track_ac_id=track["ac_track"],
            track_ac_config=track.get("ac_config", ""),
            player_car=player_entry,
            ai_cars=ai_cars,
            sessions=[SessionDef("Race", session_type=3, laps=rnd.get("laps", 10))],
            ai_level=ai_level,
            weather=0,
            time_of_day=13,
        )
        return config, track

    def _race_round(self) -> None:
        config, track = self._build_round_config()
        if not config:
            return
        champ_ctx = {
            "championship_id": self._mgr.state.championship_id,
            "slot": self._slot,
            "round_index": self._mgr.state.current_round,
        }
        from screens.pre_race_screen import PreRaceScreen
        self.push(PreRaceScreen(
            config=config, car=self._car, track=track, championship=champ_ctx))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._to_menu()
        if self._class_tabs:
            self._class_tabs.handle_event(event)
        if self._btn_race:
            self._btn_race.handle_event(event)
        if self._btn_menu:
            self._btn_menu.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    # ── Rendering ─────────────────────────────────────────────────────────────
    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        st = self._mgr.state
        hdr = fm.render(self._cdef["display_name"], 32, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))
        sub = fm.render(
            "Season {}  ·  {}  ·  Round {}/{}".format(
                st.season_year,
                self._car["display_name"] if self._car else st.player_car_id,
                min(st.current_round + 1, self._mgr.total_rounds()),
                self._mgr.total_rounds()),
            18, theme.SILVER)
        surface.blit(sub, (60, 58))
        pygame.draw.line(surface, theme.GOLD, (60, 90), (w - 60, 90), 1)

        self._draw_calendar(surface)
        self._draw_standings(surface)

        if self._btn_race:
            self._btn_race.draw(surface)
        if self._btn_menu:
            self._btn_menu.draw(surface)

    def _draw_calendar(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(60, 110, 520, 500)
        theme.draw_panel(surface, panel, alpha=220)
        x, y = panel.x + 20, panel.y + 16
        lbl = fm.render("CALENDAR", 18, theme.SILVER)
        surface.blit(lbl, (x, y))
        y += 30

        rounds = self._mgr.rounds()
        done = {r.round_index: r for r in self._mgr.state.completed_rounds}
        for i, rnd in enumerate(rounds):
            track = self._tracks.get(rnd["track_id"], {})
            is_next = (i == self._mgr.state.current_round
                       and not self._mgr.state.finished)
            row = pygame.Rect(x - 6, y - 2, panel.width - 28, 40)
            if is_next:
                pygame.draw.rect(surface, theme.ACCENT_DIM, row)
                pygame.draw.rect(surface, theme.GOLD, row, 1)

            name = rnd.get("name", track.get("display_name", rnd["track_id"]))
            ns = fm.render("{}. {}".format(i + 1, name), 16,
                           theme.GOLD if is_next else theme.WHITE, bold=is_next)
            surface.blit(ns, (x, y))

            classes = "/".join(rnd.get("classes", []))
            cs = fm.render("{}  ·  {} laps".format(classes, rnd.get("laps", "—")),
                           12, theme.GRAY)
            surface.blit(cs, (x, y + 18))

            if i in done:
                r = done[i]
                res = "P{}".format(r.player_position) if r.player_position else "DNF"
                rs = fm.render("YOU: {}  (+{})".format(res, r.player_points),
                               13, theme.GREEN if r.player_position == 1 else theme.SILVER)
                surface.blit(rs, (panel.right - rs.get_width() - 28, y + 4))
            y += 44

    def _draw_standings(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(600, 110, 640, 520)
        theme.draw_panel(surface, panel, alpha=220)
        lbl = fm.render("STANDINGS", 18, theme.SILVER)
        surface.blit(lbl, (panel.x + 20, panel.y + 16))

        if self._class_tabs:
            self._class_tabs.draw(surface)

        cls = self._classes[self._sel_class] if self._classes else ""
        rows = self._mgr.standings_by_class().get(cls, [])

        x, y = panel.x + 20, panel.y + 100
        cols = [x, x + 50, x + 300, x + 430, x + 520]
        for i, htxt in enumerate(["POS", "DRIVER", "TEAM", "PTS", "WINS"]):
            hs = fm.render(htxt, 13, theme.GRAY_DIM)
            surface.blit(hs, (cols[i], y))
        y += 22
        pygame.draw.line(surface, theme.BORDER, (x, y), (panel.right - 20, y), 1)
        y += 8

        if not rows:
            ns = fm.render("No results yet — race the first round.", 15, theme.GRAY)
            surface.blit(ns, (x, y + 6))
            return

        player_name = self._mgr.state.player_name
        for pos, s in enumerate(rows[:14], start=1):
            is_player = s.driver_name == player_name
            col = theme.GOLD if is_player else theme.WHITE
            cells = [str(pos), s.driver_name[:22], s.team[:16],
                     str(s.points), str(s.wins)]
            for i, cell in enumerate(cells):
                cs = fm.render(cell, 14, col, bold=is_player)
                surface.blit(cs, (cols[i], y))
            y += 24
