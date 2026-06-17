import os
import pygame
from typing import Optional

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button, Slider
from core import settings
from engines.ac.ac_detector import find_ac_install


class OptionsScreen(BaseScreen):
    def __init__(self):
        super().__init__()
        self._ac_path = settings.get("ac_path_override", "")
        self._player_name = settings.get("player_name", "Player")
        self._audio_vol = settings.get("audio_volume", 0.8) * 100
        self._music_vol = settings.get("music_volume", 0.5) * 100
        self._detected_path = ""
        self._status_msg = ""
        self._sliders: list = []
        self._btn_detect: Optional[Button] = None
        self._btn_save: Optional[Button] = None
        self._btn_back: Optional[Button] = None
        self._btn_wizard: Optional[Button] = None
        self._editing_path = False
        self._editing_name = False

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        detected = find_ac_install(self._ac_path)
        self._detected_path = detected or "Not found"

        self._sliders = [
            Slider(pygame.Rect(300, 260, 400, 24), 0, 100, self._audio_vol, 5,
                   "AUDIO VOLUME",
                   on_change=lambda v: setattr(self, "_audio_vol", v)),
            Slider(pygame.Rect(300, 320, 400, 24), 0, 100, self._music_vol, 5,
                   "MUSIC VOLUME",
                   on_change=lambda v: setattr(self, "_music_vol", v)),
        ]
        self._btn_detect = Button(
            rect=pygame.Rect(700, 174, 200, 36),
            label="AUTO-DETECT",
            on_click=self._auto_detect,
        )
        self._btn_save = Button(
            rect=pygame.Rect(900, 640, 200, 46),
            label="SAVE  ▶",
            on_click=self._save,
            color=theme.BG_DARK, bg=theme.GOLD,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 640, 160, 46),
            label="◀  BACK",
            on_click=self.pop,
        )
        self._btn_wizard = Button(
            rect=pygame.Rect(280, 640, 240, 46),
            label="⚙  RE-RUN SETUP",
            on_click=self._open_wizard,
        )

    def _auto_detect(self) -> None:
        path = find_ac_install()
        if path:
            self._ac_path = path
            self._detected_path = path
            self._status_msg = "Found AC at: {}".format(path)
        else:
            self._status_msg = "Could not auto-detect AC. Please set path manually."

    def _save(self) -> None:
        settings.set("ac_path_override", self._ac_path)
        settings.set("player_name", self._player_name)
        settings.set("audio_volume", self._audio_vol / 100)
        settings.set("music_volume", self._music_vol / 100)
        self._status_msg = "Settings saved."
        self.pop()

    def _open_wizard(self) -> None:
        settings.set("setup_complete", False)
        from screens.setup_wizard_screen import SetupWizardScreen
        self.push(SetupWizardScreen())

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pop()
            if self._editing_name:
                if event.key == pygame.K_BACKSPACE:
                    self._player_name = self._player_name[:-1]
                elif event.key == pygame.K_RETURN:
                    self._editing_name = False
                elif event.unicode and len(self._player_name) < 24:
                    self._player_name += event.unicode
                return
            if self._editing_path:
                if event.key == pygame.K_BACKSPACE:
                    self._ac_path = self._ac_path[:-1]
                elif event.key == pygame.K_RETURN:
                    self._editing_path = False
                elif event.unicode:
                    self._ac_path += event.unicode
                return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            name_rect = getattr(self, "_name_rect", None)
            path_rect = getattr(self, "_path_rect", None)
            self._editing_name = bool(name_rect and name_rect.collidepoint(event.pos))
            self._editing_path = bool(path_rect and path_rect.collidepoint(event.pos))

        for s in self._sliders:
            s.handle_event(event)
        if self._btn_detect:
            self._btn_detect.handle_event(event)
        if self._btn_save:
            self._btn_save.handle_event(event)
        if self._btn_back:
            self._btn_back.handle_event(event)
        if self._btn_wizard:
            self._btn_wizard.handle_event(event)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)

        hdr = fm.render("OPTIONS", 36, theme.GOLD, bold=True, shadow=True)
        surface.blit(hdr, (60, 16))
        pygame.draw.line(surface, theme.GOLD, (60, 70), (600, 70), 1)

        x = 60
        y = 86

        lbl = fm.render("PLAYER NAME", 16, theme.GRAY_DIM)
        surface.blit(lbl, (x, y))
        y += lbl.get_height() + 4

        name_rect = pygame.Rect(300, y, 500, 36)
        bg = theme.ACCENT_DIM if self._editing_name else theme.BG_PANEL
        pygame.draw.rect(surface, bg, name_rect)
        pygame.draw.rect(surface, theme.GOLD if self._editing_name else theme.BORDER, name_rect, 1)
        cursor = "|" if self._editing_name and int(pygame.time.get_ticks() / 500) % 2 == 0 else ""
        ns = fm.render(self._player_name + cursor, 20, theme.WHITE)
        surface.blit(ns, (name_rect.x + 8, name_rect.centery - ns.get_height() // 2))
        self._name_rect = name_rect
        y += 50

        lbl2 = fm.render("ASSETTO CORSA INSTALL PATH", 16, theme.GRAY_DIM)
        surface.blit(lbl2, (x, y))
        y += lbl2.get_height() + 4

        path_rect = pygame.Rect(300, y, 390, 36)
        bg2 = theme.ACCENT_DIM if self._editing_path else theme.BG_PANEL
        pygame.draw.rect(surface, bg2, path_rect)
        pygame.draw.rect(surface, theme.GOLD if self._editing_path else theme.BORDER, path_rect, 1)
        cursor2 = "|" if self._editing_path and int(pygame.time.get_ticks() / 500) % 2 == 0 else ""
        display_path = self._ac_path[-38:] + cursor2 if len(self._ac_path) > 38 else self._ac_path + cursor2
        ps = fm.render(display_path, 16, theme.WHITE)
        surface.blit(ps, (path_rect.x + 8, path_rect.centery - ps.get_height() // 2))
        self._path_rect = path_rect

        if self._btn_detect:
            self._btn_detect.draw(surface)

        y += 46
        det_col = theme.GREEN if self._detected_path != "Not found" else theme.RED
        det_s = fm.render("Detected: {}".format(self._detected_path), 14, det_col)
        surface.blit(det_s, (x, y + 8))

        for s in self._sliders:
            s.draw(surface)

        if self._status_msg:
            msg_s = fm.render(self._status_msg, 16, theme.AMBER)
            surface.blit(msg_s, (60, h - 90))

        if self._btn_save:
            self._btn_save.draw(surface)
        if self._btn_back:
            self._btn_back.draw(surface)
        if self._btn_wizard:
            self._btn_wizard.draw(surface)
