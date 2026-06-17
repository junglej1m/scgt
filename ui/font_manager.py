import os
from typing import Dict, Optional
import pygame

from core.asset_loader import font_path


_cache: Dict[tuple, pygame.font.Font] = {}

_SYSTEM_FALLBACKS = [
    "couriernew", "courier new", "lucidaconsole", "consolas",
    "arial", "sans-serif",
]


def get(size: int, bold: bool = False, name: str = "scgt_main") -> pygame.font.Font:
    key = (name, size, bold)
    if key in _cache:
        return _cache[key]

    custom = font_path("{}.ttf".format(name))
    font = None
    if os.path.isfile(custom):
        try:
            font = pygame.font.Font(custom, size)
        except pygame.error:
            font = None

    if font is None:
        for fallback in _SYSTEM_FALLBACKS:
            try:
                sys_font = pygame.font.SysFont(fallback, size, bold=bold)
                if sys_font:
                    font = sys_font
                    break
            except Exception:
                pass

    if font is None:
        font = pygame.font.Font(None, size)

    _cache[key] = font
    return font


def render(text: str, size: int, color: tuple,
           bold: bool = False, name: str = "scgt_main",
           shadow: bool = False, shadow_color: tuple = (0, 0, 0),
           shadow_offset: int = 2) -> pygame.Surface:
    font = get(size, bold, name)
    if shadow:
        shadow_surf = font.render(text, True, shadow_color)
        text_surf = font.render(text, True, color)
        w = text_surf.get_width() + shadow_offset
        h = text_surf.get_height() + shadow_offset
        result = pygame.Surface((w, h), pygame.SRCALPHA)
        result.blit(shadow_surf, (shadow_offset, shadow_offset))
        result.blit(text_surf, (0, 0))
        return result
    return font.render(text, True, color)


def render_centered(surface: pygame.Surface, text: str, size: int,
                    color: tuple, y: int, bold: bool = False,
                    shadow: bool = False) -> None:
    surf = render(text, size, color, bold=bold, shadow=shadow)
    x = (surface.get_width() - surf.get_width()) // 2
    surface.blit(surf, (x, y))
