import pygame
from typing import Optional, List

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button, MenuList, MenuItem
from core import save_manager, settings
from core.championship import ChampionshipManager


class ChampionshipScreen(BaseScreen):
    def __init__(self):
        super().__init__()
        self._mgr = ChampionshipManager()
        self._championships: List[dict] = []
        self._selected_champ = 0
        self._menu: Optional[MenuList] = None
        self._btn_start: Optional[Button] = None
        self._btn_back: Optional[Button] = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._championships = self._mgr.available_championships()
        self._menu = MenuList(
            items=[
                MenuItem(c["display_name"],
                         on_select=lambda i=i: self._select_champ(i),
                         sublabel=c.get("short_name", ""))
                for i, c in enumerate(self._championships)
            ],
            rect=pygame.Rect(60, 160, 500, 56 * len(self._championships) + 10),
            item_height=56,
            font_size=24,
        )
        self._btn_start = Button(
            rect=pygame.Rect(900, 640, 240, 46),
            label="START SEASON  ▶",
            on_click=self._start_championship,
            color=theme.BG_DARK, bg=theme.GOLD,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )
        self._sync_start_label()

    def _select_champ(self, idx: int) -> None:
        self._selected_champ = idx
        self._sync_start_label()

    def _sync_start_label(self) -> None:
        if not self._btn_start or not self._championships:
            return
        champ = self._championships[self._selected_champ]
        self._btn_start.label = (
            "RESUME SEASON  ▶" if self._has_save(champ["id"]) else "START SEASON  ▶")

    @staticmethod
    def _has_save(championship_id: str) -> bool:
        return save_manager.read_save(championship_id, 0) is not None

    def _start_championship(self) -> None:
        if not self._championships:
            return
        champ = self._championships[self._selected_champ]

        # Resume an existing season straight into the hub.
        if self._has_save(champ["id"]):
            mgr = ChampionshipManager()
            if mgr.load(champ["id"], 0):
                settings.set("season_year", mgr.state.season_year)
                from screens.championship_hub_screen import ChampionshipHubScreen
                self.push(ChampionshipHubScreen(mgr, slot=0))
                return

        # New season: lock the season year to the championship's era so the
        # car/track roster the player picks from matches the field they race.
        settings.set("season_year", self._mgr.default_season_year(champ["id"]))
        from screens.car_select_screen import CarSelectScreen
        self.push(CarSelectScreen(
            mode="championship",
            championship_data={"championship_id": champ["id"]},
        ))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.pop()
        if self._menu:
            self._menu.handle_event(event)
        if self._btn_start:
            self._btn_start.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)

    def update(self, dt: float) -> None:
        if self._menu:
            self._menu.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("CHAMPIONSHIP", 36, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))
        pygame.draw.line(surface, theme.GOLD, (60, 72), (600, 72), 1)

        sel_lbl = fm.render("SELECT CHAMPIONSHIP", 18, theme.SILVER)
        surface.blit(sel_lbl, (60, 88))

        if self._menu:
            self._menu.draw(surface)

        if self._championships:
            self._draw_champ_details(surface)

        if self._btn_start:
            self._btn_start.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)

    def _draw_champ_details(self, surface: pygame.Surface) -> None:
        champ = self._championships[self._selected_champ]
        panel = pygame.Rect(580, 100, 660, 500)
        theme.draw_panel(surface, panel, alpha=220)

        x, y = panel.x + 24, panel.y + 20

        name = fm.render(champ["display_name"], 28, theme.GOLD, bold=True, shadow=True)
        surface.blit(name, (x, y))
        y += name.get_height() + 6

        if champ.get("recommended"):
            rec = fm.render("★ RECOMMENDED FOR NEW PLAYERS", 14, theme.GREEN, bold=True)
            surface.blit(rec, (x, y))
            y += rec.get_height() + 6

        desc_lines = _wrap_text(champ.get("description", ""), 46)
        for line in desc_lines:
            ds = fm.render(line, 15, theme.GRAY)
            surface.blit(ds, (x, y))
            y += ds.get_height() + 3
        y += 14

        pygame.draw.line(surface, theme.BORDER, (x, y), (panel.right - 24, y), 1)
        y += 14

        seasons = champ.get("seasons", [])
        if seasons:
            season = seasons[0]
            rounds = season.get("rounds", [])
            rounds_lbl = fm.render("{} ROUNDS:".format(len(rounds)), 16, theme.SILVER)
            surface.blit(rounds_lbl, (x, y))
            y += rounds_lbl.get_height() + 6

            for i, rnd in enumerate(rounds):
                rs = fm.render(
                    "  {}. {}  ·  {} laps".format(
                        i + 1, rnd.get("name", rnd["track_id"]), rnd["laps"]
                    ), 14, theme.WHITE
                )
                surface.blit(rs, (x, y))
                y += rs.get_height() + 3

        y += 10
        pts_lbl = fm.render(
            "Points: {}".format("  ".join(str(p) for p in champ.get("points_table", [])[:10])),
            13, theme.GRAY_DIM
        )
        surface.blit(pts_lbl, (x, y))


def _wrap_text(text: str, chars: int) -> List[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= chars:
            cur = cur + " " + w if cur else w
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines
