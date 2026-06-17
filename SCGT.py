"""
Sports Car GT — launcher entry point.
Requires Assetto Corsa (Steam App ID 244210) to be installed.
"""
import os
import sys

# Ensure the scgt/ directory is on the path regardless of how we're invoked
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import pygame

from core.screen_manager import ScreenManager
from core import settings
from screens.intro_screen import IntroScreen
from ui import theme


def main() -> None:
    pygame.init()
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

    res = settings.get("resolution", [1280, 720])
    fullscreen = settings.get("fullscreen", False)

    flags = pygame.SCALED
    if fullscreen:
        flags |= pygame.FULLSCREEN

    surface = pygame.display.set_mode(tuple(res), flags)
    pygame.display.set_caption("Sports Car GT")

    try:
        icon_path = os.path.join(_HERE, "assets", "images", "logo_scgt.png")
        if os.path.isfile(icon_path):
            icon = pygame.image.load(icon_path)
            pygame.display.set_icon(icon)
    except pygame.error:
        pass

    clock = pygame.time.Clock()
    manager = ScreenManager(surface)

    if not settings.get("setup_complete", False):
        from screens.setup_wizard_screen import SetupWizardScreen
        manager.push(SetupWizardScreen())
    else:
        manager.push(IntroScreen())

    running = True
    while running:
        dt = clock.tick(theme.FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                _toggle_fullscreen(surface, manager)
            if event.type == pygame.VIDEORESIZE:
                manager.resize(surface)
            if not manager.is_empty():
                manager.handle_event(event)

        if manager.is_empty():
            running = False
            break

        manager.update(dt)
        manager.draw()
        pygame.display.flip()

    pygame.quit()


def _toggle_fullscreen(surface: pygame.Surface, manager: ScreenManager) -> None:
    is_full = bool(surface.get_flags() & pygame.FULLSCREEN)
    res = settings.get("resolution", [1280, 720])
    flags = pygame.SCALED | (0 if is_full else pygame.FULLSCREEN)
    new_surf = pygame.display.set_mode(
        (0, 0) if not is_full else tuple(res), flags
    )
    manager.resize(new_surf)


if __name__ == "__main__":
    main()
