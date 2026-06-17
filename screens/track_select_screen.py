import json
import os
import pygame
from typing import List, Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button
from core import asset_loader


def _load_tracks() -> List[dict]:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "data", "tracks.json"), encoding="utf-8") as f:
        return json.load(f)


class TrackSelectScreen(BaseScreen):
    def __init__(self, selected_car: dict, mode: str = "quick_race",
                 championship_data: dict = None):
        super().__init__()
        self._car = selected_car
        self._mode = mode
        self._champ_data = championship_data
        self._tracks: List[dict] = []
        self._selected = 0
        self._btn_next: Optional[Button] = None
        self._btn_back: Optional[Button] = None

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._tracks = _load_tracks()
        self._btn_next = Button(
            rect=pygame.Rect(900, 640, 220, 46),
            label="RACE OPTIONS  ▶",
            on_click=self._next,
            color=theme.BG_DARK,
            bg=theme.GOLD,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )

    def _next(self) -> None:
        if not self._tracks:
            return
        track = self._tracks[self._selected]
        from screens.race_config_screen import RaceConfigScreen
        self.push(RaceConfigScreen(
            selected_car=self._car,
            selected_track=track,
            mode=self._mode,
            championship_data=self._champ_data,
        ))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pop()
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._selected = max(0, self._selected - 1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._selected = min(len(self._tracks) - 1, self._selected + 1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._next()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            LIST_X, LIST_Y = 60, 120
            for i in range(len(self._tracks)):
                ir = pygame.Rect(LIST_X, LIST_Y + i * 72, 380, 68)
                if ir.collidepoint(event.pos):
                    self._selected = i

        if self._btn_next:
            self._btn_next.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("SELECT TRACK", 32, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))

        car_info = fm.render(
            "Car: {}  [{}]".format(self._car["display_name"], self._car["class"]),
            18, theme.SILVER
        )
        surface.blit(car_info, (60, 60))

        pygame.draw.line(surface, theme.GOLD, (60, 96), (620, 96), 1)

        self._draw_track_list(surface)
        self._draw_track_details(surface)

        if self._btn_next:
            self._btn_next.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)

    def _draw_track_list(self, surface: pygame.Surface) -> None:
        LIST_X, LIST_Y, ITEM_H = 60, 110, 72
        for i, track in enumerate(self._tracks):
            ir = pygame.Rect(LIST_X, LIST_Y + i * ITEM_H, 380, ITEM_H - 4)
            is_sel = (i == self._selected)
            bg = theme.ACCENT_DIM if is_sel else theme.BG_PANEL
            pygame.draw.rect(surface, bg, ir)
            pygame.draw.rect(surface, theme.GOLD if is_sel else theme.BORDER, ir, 1)

            name = fm.render(track["display_name"], 22,
                              theme.GOLD if is_sel else theme.WHITE, bold=is_sel)
            surface.blit(name, (ir.x + 14, ir.y + 10))

            loc = fm.render(
                "{}  ·  {:.2f} km  ·  {} corners".format(
                    track["location"], track["length_km"], track["corners"]
                ), 13, theme.GRAY
            )
            surface.blit(loc, (ir.x + 14, ir.y + 40))

    def _draw_track_details(self, surface: pygame.Surface) -> None:
        if not self._tracks:
            return
        track = self._tracks[self._selected]
        panel = pygame.Rect(470, 110, 750, 490)
        theme.draw_panel(surface, panel, alpha=230)

        x, y = panel.x + 24, panel.y + 20

        map_img = asset_loader.image_scaled(
            "tracks/{}".format(track.get("image", "")), (320, 200)
        )
        if map_img:
            surface.blit(map_img, (panel.right - 344, panel.y + 20))
        else:
            placeholder = pygame.Rect(panel.right - 344, panel.y + 20, 320, 200)
            theme.draw_panel(surface, placeholder, bg=theme.BG_MID, border=theme.BORDER)
            no_img = fm.render("TRACK MAP", 18, theme.GRAY_DIM)
            surface.blit(no_img, (placeholder.centerx - no_img.get_width() // 2,
                                   placeholder.centery - no_img.get_height() // 2))

        name = fm.render(track["full_name"], 30, theme.GOLD, bold=True, shadow=True)
        surface.blit(name, (x, y))
        y += name.get_height() + 6

        loc = fm.render(track["location"], 18, theme.SILVER)
        surface.blit(loc, (x, y))
        y += loc.get_height() + 14

        pygame.draw.line(surface, theme.BORDER, (x, y), (panel.right - 24, y), 1)
        y += 14

        stats = [
            ("Length",  "{:.2f} km".format(track["length_km"])),
            ("Corners", str(track["corners"])),
            ("Default Laps", str(track["laps_default"])),
        ]
        for label, val in stats:
            ls = fm.render("{}: ".format(label), 16, theme.GRAY_DIM)
            vs = fm.render(val, 16, theme.WHITE)
            surface.blit(ls, (x, y))
            surface.blit(vs, (x + ls.get_width(), y))
            y += ls.get_height() + 6

        y += 8
        desc_lines = _wrap_text(track.get("description", ""), 50)
        for line in desc_lines:
            ds = fm.render(line, 15, theme.GRAY)
            surface.blit(ds, (x, y))
            y += ds.get_height() + 3

        if track.get("note"):
            y += 8
            note = fm.render("Note: {}".format(track["note"]), 13, theme.ACCENT)
            surface.blit(note, (x, y))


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
