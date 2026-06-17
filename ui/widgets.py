import pygame
from typing import Callable, List, Optional, Tuple

from ui import theme
from ui import font_manager as fm
from ui import sfx


class Button:
    def __init__(self, rect: pygame.Rect, label: str, font_size: int = 22,
                 color: tuple = theme.WHITE, hover_color: tuple = theme.GOLD,
                 bg: tuple = theme.BG_PANEL, border: tuple = theme.BORDER,
                 on_click: Optional[Callable] = None):
        self.rect = rect
        self.label = label
        self.font_size = font_size
        self.color = color
        self.hover_color = hover_color
        self.bg = bg
        self.border = border
        self.on_click = on_click
        self.hovered = False
        self.enabled = True

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                sfx.click()
                if self.on_click:
                    self.on_click()
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        col = theme.ACCENT_DIM if self.hovered else self.bg
        pygame.draw.rect(surface, col, self.rect)
        border_col = theme.ACCENT if self.hovered else self.border
        pygame.draw.rect(surface, border_col, self.rect, 1)
        text_color = self.hover_color if self.hovered else self.color
        if not self.enabled:
            text_color = theme.GRAY_DIM
        surf = fm.render(self.label, self.font_size, text_color, bold=self.hovered)
        x = self.rect.centerx - surf.get_width() // 2
        y = self.rect.centery - surf.get_height() // 2
        surface.blit(surf, (x, y))


class MenuItem:
    def __init__(self, label: str, on_select: Optional[Callable] = None,
                 sublabel: str = ""):
        self.label = label
        self.sublabel = sublabel
        self.on_select = on_select
        self.hovered = False
        self.selected = False


class MenuList:
    def __init__(self, items: List[MenuItem], rect: pygame.Rect,
                 item_height: int = 54, font_size: int = 26):
        self.items = items
        self.rect = rect
        self.item_height = item_height
        self.font_size = font_size
        self._selected_idx = 0
        self._anim_time = 0.0

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._selected_idx = (self._selected_idx - 1) % len(self.items)
                sfx.click()
                return True
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self._selected_idx = (self._selected_idx + 1) % len(self.items)
                sfx.click()
                return True
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT):
                item = self.items[self._selected_idx]
                sfx.select()
                if item.on_select:
                    item.on_select()
                return True
        if event.type == pygame.MOUSEMOTION:
            for i, item in enumerate(self.items):
                ir = pygame.Rect(self.rect.x, self.rect.y + i * self.item_height,
                                 self.rect.width, self.item_height)
                item.hovered = ir.collidepoint(event.pos)
                if item.hovered:
                    self._selected_idx = i
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, item in enumerate(self.items):
                ir = pygame.Rect(self.rect.x, self.rect.y + i * self.item_height,
                                 self.rect.width, self.item_height)
                if ir.collidepoint(event.pos):
                    self._selected_idx = i
                    sfx.select()
                    if item.on_select:
                        item.on_select()
                    return True
        return False

    def update(self, dt: float) -> None:
        self._anim_time += dt

    def draw(self, surface: pygame.Surface) -> None:
        for i, item in enumerate(self.items):
            ir = pygame.Rect(self.rect.x, self.rect.y + i * self.item_height,
                             self.rect.width, self.item_height - 2)
            is_sel = (i == self._selected_idx)
            bg = theme.ACCENT_DIM if is_sel else theme.BG_PANEL
            pygame.draw.rect(surface, bg, ir)
            if is_sel:
                pulse = abs(pygame.time.get_ticks() % 1000 - 500) / 500
                bar_color = tuple(int(a + (b - a) * pulse) for a, b in
                                  zip(theme.ACCENT_DIM, theme.ACCENT))
                pygame.draw.rect(surface, bar_color, pygame.Rect(ir.x, ir.y, 4, ir.height))

            pygame.draw.rect(surface, theme.BORDER, ir, 1)
            text_color = theme.GOLD if is_sel else theme.WHITE
            ts = fm.render(item.label, self.font_size, text_color,
                           bold=is_sel, shadow=is_sel)
            surface.blit(ts, (ir.x + 20, ir.centery - ts.get_height() // 2))

            if item.sublabel:
                ss = fm.render(item.sublabel, 14, theme.GRAY)
                surface.blit(ss, (ir.right - ss.get_width() - 16,
                                  ir.centery - ss.get_height() // 2))


class Slider:
    def __init__(self, rect: pygame.Rect, min_val: float, max_val: float,
                 value: float, step: float = 1.0,
                 label: str = "", on_change: Optional[Callable] = None):
        self.rect = rect
        self.min_val = min_val
        self.max_val = max_val
        self.value = value
        self.step = step
        self.label = label
        self.on_change = on_change
        self._dragging = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._dragging = True
                self._update_from_mouse(event.pos[0])
                return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging = False
        if event.type == pygame.MOUSEMOTION and self._dragging:
            self._update_from_mouse(event.pos[0])
            return True
        return False

    def _update_from_mouse(self, mx: int) -> None:
        t = (mx - self.rect.x) / max(self.rect.width, 1)
        raw = self.min_val + t * (self.max_val - self.min_val)
        stepped = round(raw / self.step) * self.step
        self.value = max(self.min_val, min(self.max_val, stepped))
        if self.on_change:
            self.on_change(self.value)

    def draw(self, surface: pygame.Surface) -> None:
        track_rect = pygame.Rect(self.rect.x, self.rect.centery - 3,
                                 self.rect.width, 6)
        pygame.draw.rect(surface, theme.BG_MID, track_rect)
        t = (self.value - self.min_val) / max(self.max_val - self.min_val, 1)
        fill_w = int(track_rect.width * t)
        if fill_w > 0:
            pygame.draw.rect(surface, theme.ACCENT,
                             pygame.Rect(track_rect.x, track_rect.y, fill_w, 6))
        pygame.draw.rect(surface, theme.BORDER, track_rect, 1)

        handle_x = self.rect.x + int(t * self.rect.width)
        handle_rect = pygame.Rect(handle_x - 6, self.rect.centery - 10, 12, 20)
        pygame.draw.rect(surface, theme.GOLD if self._dragging else theme.SILVER,
                         handle_rect)
        pygame.draw.rect(surface, theme.BORDER, handle_rect, 1)

        if self.label:
            ls = fm.render(self.label, 16, theme.GRAY)
            surface.blit(ls, (self.rect.x, self.rect.y - ls.get_height() - 4))

        vs = fm.render(str(int(self.value)), 18, theme.WHITE)
        surface.blit(vs, (self.rect.right + 8, self.rect.centery - vs.get_height() // 2))


class TabBar:
    def __init__(self, tabs: List[str], rect: pygame.Rect,
                 on_change: Optional[Callable] = None):
        self.tabs = tabs
        self.rect = rect
        self.on_change = on_change
        self.selected = 0
        self._tab_w = rect.width // max(len(tabs), 1)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, tab in enumerate(self.tabs):
                tr = pygame.Rect(self.rect.x + i * self._tab_w, self.rect.y,
                                 self._tab_w, self.rect.height)
                if tr.collidepoint(event.pos):
                    self.selected = i
                    sfx.click()
                    if self.on_change:
                        self.on_change(i)
                    return True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT and self.selected > 0:
                self.selected -= 1
                sfx.click()
                if self.on_change:
                    self.on_change(self.selected)
                return True
            if event.key == pygame.K_RIGHT and self.selected < len(self.tabs) - 1:
                self.selected += 1
                sfx.click()
                if self.on_change:
                    self.on_change(self.selected)
                return True
        return False

    def draw(self, surface: pygame.Surface) -> None:
        for i, tab in enumerate(self.tabs):
            tr = pygame.Rect(self.rect.x + i * self._tab_w, self.rect.y,
                             self._tab_w, self.rect.height)
            is_sel = (i == self.selected)
            bg = theme.BG_MID if is_sel else theme.BG_DARK
            pygame.draw.rect(surface, bg, tr)
            border_col = theme.GOLD if is_sel else theme.BORDER
            pygame.draw.rect(surface, border_col, tr, 1 if not is_sel else 2)
            color = theme.GOLD if is_sel else theme.GRAY
            ts = fm.render(tab, 20, color, bold=is_sel)
            surface.blit(ts, (tr.centerx - ts.get_width() // 2,
                               tr.centery - ts.get_height() // 2))
