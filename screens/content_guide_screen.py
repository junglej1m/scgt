import webbrowser
import pygame
from typing import Callable, List, Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button, TabBar
import config as cfg


_OVERTAKE_URL = "https://www.overtake.gg/search/?q={}&c[category]=assetto-corsa-mods"
_RD_URL       = "https://www.racedepartment.com/downloads/?q={}"


def _search_url(hint: str) -> str:
    """Build an Overtake.gg search URL for the given hint string."""
    query = hint.replace(" ", "+")
    return _OVERTAKE_URL.format(query)


class ContentGuideScreen(BaseScreen):
    """
    Shows each missing car / track with download links so the user can find
    and install the required AC mods.  Pushed from SetupWizardScreen and
    reachable from Options.
    """

    def __init__(
        self,
        missing_cars: List[dict],
        missing_tracks: List[dict],
        on_recheck: Optional[Callable] = None,
    ):
        super().__init__()
        self._missing_cars = missing_cars
        self._missing_tracks = missing_tracks
        self._on_recheck = on_recheck

        self._tab = 0          # 0 = Cars, 1 = Tracks
        self._scroll = 0
        self._bundled_cars = 0
        self._bundled_tracks = 0
        self._tabs: Optional[TabBar] = None
        self._btn_back: Optional[Button] = None
        self._btn_recheck: Optional[Button] = None
        self._row_rects: List[tuple] = []  # (rect, url) for click handling

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        bundled_c = sum(1 for c in self._missing_cars if c.get("bundled"))
        bundled_t = sum(1 for t in self._missing_tracks if t.get("bundled"))
        self._bundled_cars   = bundled_c
        self._bundled_tracks = bundled_t

        self._tabs = TabBar(
            tabs=["Missing Cars ({})".format(len(self._missing_cars)),
                  "Missing Tracks ({})".format(len(self._missing_tracks))],
            rect=pygame.Rect(0, 56, 1280, 44),
            on_change=self._on_tab_change,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 660, 160, 42),
            label="◀  BACK",
            on_click=self.pop,
        )
        if self._on_recheck:
            self._btn_recheck = Button(
                rect=pygame.Rect(900, 660, 260, 42),
                label="RE-CHECK CONTENT  ▶",
                on_click=self._recheck,
                color=theme.BG_DARK, bg=theme.GOLD,
            )

    def on_resume(self) -> None:
        pass

    def _on_tab_change(self, idx: int) -> None:
        self._tab = idx
        self._scroll = 0

    def _recheck(self) -> None:
        if self._on_recheck:
            self._on_recheck()
        self.pop()

    # ── Events ────────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._tabs:
            self._tabs.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)
        if self._btn_recheck:
            self._btn_recheck.handle_event(event)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pop()
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._scroll = max(0, self._scroll - 1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._scroll += 1

        if event.type == pygame.MOUSEWHEEL:
            self._scroll = max(0, self._scroll - event.y)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, url in self._row_rects:
                if rect.collidepoint(event.pos):
                    webbrowser.open(url)
                    break

    def update(self, dt: float) -> None:
        pass

    # ── Drawing ───────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("CONTENT INSTALL GUIDE", 30, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 14))

        if cfg.BUNDLE_MODS:
            bundled_total = self._bundled_cars + self._bundled_tracks
            if bundled_total:
                sub = fm.render(
                    "{} item(s) are included in the base pack and will be auto-installed.  "
                    "Remaining items need manual download.".format(bundled_total),
                    15, theme.AMBER
                )
            else:
                sub = fm.render(
                    "Click a row to search on Overtake.gg — download and install into your AC content folder.",
                    15, theme.GRAY
                )
        else:
            sub = fm.render(
                "Click a row to search on Overtake.gg — download the mod and install it into your AC content folder.",
                15, theme.GRAY
            )
        surface.blit(sub, (60, 44 - sub.get_height()))

        if self._tabs:
            self._tabs.draw(surface)

        LIST_Y = 110
        self._row_rects = []
        items = self._missing_cars if self._tab == 0 else self._missing_tracks

        if not items:
            ok = fm.render("✓  Nothing missing in this category!", 26, theme.GREEN, bold=True)
            surface.blit(ok, (w // 2 - ok.get_width() // 2, LIST_Y + 80))
        else:
            self._draw_items(surface, w, h, LIST_Y, items)

        if self._btn_back:
            self._btn_back.draw(surface)
        if self._btn_recheck:
            self._btn_recheck.draw(surface)

    def _draw_items(self, surface, w, h, list_y, items):
        ITEM_H = 72
        visible_items = items[self._scroll:]
        max_visible = (h - list_y - 80) // ITEM_H

        # Column header
        hdr_y = list_y - 22
        for col_x, lbl in [(80, "NAME"), (640, "AC MOD ID"), (900, "CLASS"), (1050, "")]:
            hs = fm.render(lbl, 12, theme.GRAY_DIM)
            surface.blit(hs, (col_x, hdr_y))

        for i, item in enumerate(visible_items[:max_visible]):
            row_y = list_y + i * ITEM_H
            row_rect = pygame.Rect(60, row_y, w - 120, ITEM_H - 4)

            # Alternating background
            bg = theme.BG_PANEL if i % 2 == 0 else theme.BG_MID
            pygame.draw.rect(surface, bg, row_rect)
            pygame.draw.rect(surface, theme.BORDER, row_rect, 1)

            is_bundled = cfg.BUNDLE_MODS and item.get("bundled", False)
            url = _search_url(item.get("mod_search_hint", item["display_name"]))

            if self._tab == 0:
                cls = item.get("class", "")
                cls_col = theme.class_color(cls)
                badge = pygame.Rect(row_rect.x, row_rect.y, 5, ITEM_H - 4)
                pygame.draw.rect(surface, cls_col, badge)

                name_s = fm.render(item["display_name"], 18, theme.WHITE, bold=True)
                surface.blit(name_s, (80, row_y + 6))
                hint_s = fm.render(item.get("mod_search_hint", ""), 13, theme.GRAY_DIM)
                surface.blit(hint_s, (80, row_y + 30))

                model_s = fm.render(item.get("ac_model", "—"), 14, theme.SILVER)
                surface.blit(model_s, (580, row_y + 12))

                cls_s = fm.render(cls, 16, cls_col, bold=True)
                surface.blit(cls_s, (820, row_y + 12))
            else:
                name_s = fm.render(item["display_name"], 18, theme.WHITE, bold=True)
                surface.blit(name_s, (80, row_y + 6))
                hint_s = fm.render(item.get("mod_search_hint", ""), 13, theme.GRAY_DIM)
                surface.blit(hint_s, (80, row_y + 30))

                model_s = fm.render(item.get("ac_track", "—"), 14, theme.SILVER)
                surface.blit(model_s, (580, row_y + 12))

            # Action badge on right
            btn_rect = pygame.Rect(row_rect.right - 220, row_y + 16, 200, 36)
            if is_bundled:
                pygame.draw.rect(surface, (20, 80, 20), btn_rect)
                pygame.draw.rect(surface, theme.GREEN, btn_rect, 1)
                btn_s = fm.render("✓  INCLUDED IN PACK", 13, theme.GREEN)
                surface.blit(btn_s, (btn_rect.centerx - btn_s.get_width() // 2,
                                      btn_rect.centery - btn_s.get_height() // 2))
                self._row_rects.append((pygame.Rect(0, 0, 0, 0), ""))  # no-op
            else:
                pygame.draw.rect(surface, theme.ACCENT_DIM, btn_rect)
                pygame.draw.rect(surface, theme.ACCENT, btn_rect, 1)
                btn_s = fm.render("SEARCH & DOWNLOAD  ▶", 13, theme.WHITE)
                surface.blit(btn_s, (btn_rect.centerx - btn_s.get_width() // 2,
                                      btn_rect.centery - btn_s.get_height() // 2))
                self._row_rects.append((row_rect, url))

        # Scroll indicator
        total = len(items)
        if total > max_visible:
            shown_end = self._scroll + max_visible
            scroll_s = fm.render(
                "Showing {}-{} of {}  (↑↓ or scroll to navigate)".format(
                    self._scroll + 1, min(shown_end, total), total),
                13, theme.GRAY_DIM
            )
            surface.blit(scroll_s, (60, h - 80))
