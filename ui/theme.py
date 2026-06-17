import pygame

# ── Palette ──────────────────────────────────────────────────────────────────
BG_DARK      = (6,  8, 18)
BG_MID       = (14, 18, 40)
BG_PANEL     = (20, 26, 55)
BORDER       = (40, 50, 90)
BORDER_LIT   = (70, 90, 160)

GOLD         = (212, 175, 55)
GOLD_DIM     = (140, 110, 30)
SILVER       = (192, 195, 200)
CHROME       = (220, 225, 230)

ACCENT       = (30,  144, 255)
ACCENT_DIM   = (15,   70, 140)

WHITE        = (240, 240, 245)
GRAY         = (140, 145, 160)
GRAY_DIM     = (80,  85,  100)

RED          = (220, 50,  50)
GREEN        = (50,  200, 80)
AMBER        = (255, 180, 20)

# Class colours
CLASS_P1     = (80, 200, 255)
CLASS_GT1    = (212, 175, 55)
CLASS_GT2    = (192, 195, 200)
CLASS_GTS    = (205, 127, 50)
CLASS_GTU    = (140, 185, 240)

CLASS_COLORS = {
    "P1":  CLASS_P1,
    "GT1": CLASS_GT1,
    "GT2": CLASS_GT2,
    "GTS": CLASS_GTS,
    "GTU": CLASS_GTU,
}

# ── Sizes ─────────────────────────────────────────────────────────────────────
SCREEN_W     = 1280
SCREEN_H     = 720
FPS          = 60

SIDEBAR_W    = 320
TOPBAR_H     = 60
BOTTOMBAR_H  = 60

PADDING      = 16
GAP          = 8


# ── Drawing helpers ────────────────────────────────────────────────────────────

def draw_gradient_rect(surface: pygame.Surface, rect: pygame.Rect,
                        color_top: tuple, color_bottom: tuple) -> None:
    for y in range(rect.height):
        t = y / max(rect.height - 1, 1)
        r = int(color_top[0] + (color_bottom[0] - color_top[0]) * t)
        g = int(color_top[1] + (color_bottom[1] - color_top[1]) * t)
        b = int(color_top[2] + (color_bottom[2] - color_top[2]) * t)
        pygame.draw.line(surface, (r, g, b),
                         (rect.x, rect.y + y), (rect.right - 1, rect.y + y))


def draw_panel(surface: pygame.Surface, rect: pygame.Rect,
               bg: tuple = BG_PANEL, border: tuple = BORDER,
               border_width: int = 1, alpha: int = 255) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((*bg, alpha))
    surface.blit(panel, rect.topleft)
    if border_width > 0:
        pygame.draw.rect(surface, border, rect, border_width)


def draw_stat_bar(surface: pygame.Surface, rect: pygame.Rect,
                  value: float, color: tuple = GOLD,
                  bg: tuple = BG_MID) -> None:
    """Draw a horizontal stat bar. value 0–100."""
    pygame.draw.rect(surface, bg, rect)
    fill_w = int(rect.width * max(0, min(100, value)) / 100)
    if fill_w > 0:
        fill_rect = pygame.Rect(rect.x, rect.y, fill_w, rect.height)
        pygame.draw.rect(surface, color, fill_rect)
    pygame.draw.rect(surface, BORDER, rect, 1)


def class_color(car_class: str) -> tuple:
    return CLASS_COLORS.get(car_class.upper(), SILVER)
