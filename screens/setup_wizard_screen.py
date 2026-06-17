import os
import sys
import threading
import pygame
from typing import List, Optional, Tuple

from screens.base_screen import BaseScreen
from ui import theme
from ui import font_manager as fm
from ui.widgets import Button
from core import settings
from engines.ac.ac_detector import find_ac_install, find_ac_docs, is_steam_running
import config as cfg


STEPS = ["Welcome", "Find AC", "Install Plugin", "Check Content", "Ready"]


class SetupWizardScreen(BaseScreen):
    """
    First-run setup wizard. Guides the user through:
      0  Welcome
      1  Locate Assetto Corsa installation
      2  Install the SCGT bridge plugin into AC
      3  Check which content mods are installed
      4  Complete / launch
    """

    def __init__(self, on_complete=None):
        super().__init__()
        self._step = 0
        self._on_complete = on_complete

        # State accumulated through steps
        self._ac_path = settings.get("ac_path_override", "") or ""
        self._ac_detected: Optional[str] = None
        self._plugin_status = ""          # "", "installing", "ok", "error"
        self._plugin_error = ""
        self._content_checked = False
        self._bundle_phase = ""      # "", "installing", "done"
        self._bundle_progress = ""   # current item label
        self._bundle_errors: List[str] = []
        self._installed_cars: List[str] = []
        self._installed_tracks: List[str] = []
        self._missing_cars: List[dict] = []
        self._missing_tracks: List[dict] = []

        # UI per-step
        self._btn_next: Optional[Button] = None
        self._btn_back: Optional[Button] = None
        self._btn_action: Optional[Button] = None
        self._editing_path = False
        self._anim_t = 0.0

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def on_enter(self, manager) -> None:
        super().on_enter(manager)
        self._build_nav_buttons()
        if self._step == 1 and not self._ac_detected:
            self._auto_detect()

    def on_resume(self) -> None:
        self._build_nav_buttons()

    def _build_nav_buttons(self) -> None:
        w = 1280
        self._btn_next = Button(
            rect=pygame.Rect(w - 260, 660, 200, 42),
            label=("FINISH  ▶" if self._step == len(STEPS) - 1
                   else "NEXT  ▶"),
            on_click=self._next_step,
            color=theme.BG_DARK, bg=theme.GOLD,
        )
        self._btn_back = Button(
            rect=pygame.Rect(60, 660, 160, 42),
            label="◀  BACK",
            on_click=self._prev_step,
        )
        self._btn_back.enabled = self._step > 0
        self._btn_next.enabled = self._can_proceed()

    # ── Navigation ────────────────────────────────────────────────────────────

    def _next_step(self) -> None:
        if self._step == len(STEPS) - 1:
            self._finish()
            return
        if self._step == 1:
            self._apply_ac_path()
        self._step += 1
        self._anim_t = 0.0
        if self._step == 2:
            self._start_plugin_install()
        if self._step == 3:
            self._run_content_check()
        self._build_nav_buttons()

    def _prev_step(self) -> None:
        if self._step > 0:
            self._step -= 1
            self._anim_t = 0.0
            self._build_nav_buttons()

    def _finish(self) -> None:
        settings.set("setup_complete", True)
        if self._on_complete:
            self._on_complete()
        else:
            from screens.main_menu_screen import MainMenuScreen
            self.clear_and_push(MainMenuScreen())

    def _can_proceed(self) -> bool:
        if self._step == 1:
            path = self._ac_detected or self._ac_path
            return bool(path and os.path.isfile(os.path.join(path, "acs.exe")))
        if self._step == 2:
            return self._plugin_status in ("ok", "error")
        return True

    # ── Step actions ──────────────────────────────────────────────────────────

    def _auto_detect(self) -> None:
        path = find_ac_install(self._ac_path)
        if path:
            self._ac_detected = path
            self._ac_path = path
        else:
            self._ac_detected = None
        self._build_nav_buttons()

    def _apply_ac_path(self) -> None:
        if self._ac_path:
            settings.set("ac_path_override", self._ac_path)

    def _start_plugin_install(self) -> None:
        self._plugin_status = "installing"
        self._plugin_error = ""
        thread = threading.Thread(target=self._do_install_plugin, daemon=True)
        thread.start()

    def _do_install_plugin(self) -> None:
        try:
            from engines.ac.ac_engine import ACEngine
            engine = ACEngine()
            engine.install_plugin()
            self._plugin_status = "ok"
        except Exception as e:
            self._plugin_status = "error"
            self._plugin_error = str(e)
        self._build_nav_buttons()

    def _run_content_check(self) -> None:
        self._content_checked = False
        thread = threading.Thread(target=self._do_content_check, daemon=True)
        thread.start()

    def _do_content_check(self) -> None:
        import json as _json
        ac_path = self._ac_detected or self._ac_path
        if not ac_path:
            self._content_checked = True
            return

        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        try:
            with open(os.path.join(here, "data", "cars.json"), encoding="utf-8") as f:
                all_cars = _json.load(f)
            with open(os.path.join(here, "data", "tracks.json"), encoding="utf-8") as f:
                all_tracks = _json.load(f)
        except Exception:
            self._content_checked = True
            return

        # Auto-install bundled content before scanning
        if cfg.BUNDLE_MODS:
            self._bundle_phase = "installing"
            try:
                from tools.install_bundled_content import install_bundled_content

                def _progress(label, current, total):
                    self._bundle_progress = label

                _, self._bundle_errors = install_bundled_content(
                    ac_path, progress_cb=_progress
                )
            except Exception as e:
                self._bundle_errors = [str(e)]
            self._bundle_phase = "done"

        cars_dir = os.path.join(ac_path, "content", "cars")
        tracks_dir = os.path.join(ac_path, "content", "tracks")

        installed_models = set()
        if os.path.isdir(cars_dir):
            installed_models = set(os.listdir(cars_dir))

        installed_track_ids = set()
        if os.path.isdir(tracks_dir):
            installed_track_ids = set(os.listdir(tracks_dir))

        self._missing_cars = [c for c in all_cars
                               if c["ac_model"] not in installed_models]
        self._missing_tracks = [t for t in all_tracks
                                  if t["ac_track"] not in installed_track_ids]
        self._installed_cars = [c for c in all_cars
                                  if c["ac_model"] in installed_models]
        self._installed_tracks = [t for t in all_tracks
                                   if t["ac_track"] in installed_track_ids]
        self._content_checked = True
        self._build_nav_buttons()

    # ── Events & update ───────────────────────────────────────────────────────

    def _handle_path_input(self, event: pygame.event.Event) -> None:
        path_rect = getattr(self, "_path_rect", None)
        detect_btn = getattr(self, "_detect_rect", None)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if path_rect is not None:
                self._editing_path = path_rect.collidepoint(event.pos)
        if event.type == pygame.KEYDOWN and self._editing_path:
            if event.key == pygame.K_BACKSPACE:
                self._ac_path = self._ac_path[:-1]
            elif event.key == pygame.K_RETURN:
                self._editing_path = False
                self._ac_detected = self._ac_path if os.path.isfile(
                    os.path.join(self._ac_path, "acs.exe")) else None
                self._build_nav_buttons()
            elif event.unicode:
                self._ac_path += event.unicode
                self._ac_detected = None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if detect_btn is not None and detect_btn.collidepoint(event.pos):
                self._auto_detect()

    def _skip_wizard(self) -> None:
        from screens.main_menu_screen import MainMenuScreen
        self.clear_and_push(MainMenuScreen())

    def update(self, dt: float) -> None:
        self._anim_t += dt
        if self._btn_next:
            self._btn_next.enabled = self._can_proceed()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        theme.draw_gradient_rect(surface, pygame.Rect(0, 0, w, h),
                                  theme.BG_DARK, theme.BG_MID)
        self._draw_step_bar(surface, w)
        self._draw_step_content(surface, w, h)
        if self._btn_next and self._btn_next.enabled:
            self._btn_next.draw(surface)
        if self._btn_back and self._step > 0:
            self._btn_back.draw(surface)

        if self._step == 0:
            skip = fm.render("ESC to skip setup", 13, theme.GRAY_DIM)
            surface.blit(skip, (w // 2 - skip.get_width() // 2, h - 20))

    def _draw_step_bar(self, surface: pygame.Surface, w: int) -> None:
        bar_y = 10
        step_w = w // len(STEPS)
        for i, name in enumerate(STEPS):
            x = i * step_w
            is_done = i < self._step
            is_cur  = i == self._step
            col = theme.GOLD if is_done else (theme.ACCENT if is_cur else theme.GRAY_DIM)
            pygame.draw.rect(surface, col,
                             pygame.Rect(x + 2, bar_y + 28, step_w - 4, 3))
            num_s = fm.render(str(i + 1), 14, col, bold=is_cur)
            lbl_s = fm.render(name, 13, col, bold=is_cur)
            surface.blit(num_s, (x + step_w // 2 - num_s.get_width() // 2, bar_y))
            surface.blit(lbl_s, (x + step_w // 2 - lbl_s.get_width() // 2, bar_y + 14))

    def _draw_step_content(self, surface: pygame.Surface, w: int, h: int) -> None:
        CONTENT_Y = 80
        draw_fn = [
            self._draw_welcome,
            self._draw_find_ac,
            self._draw_install_plugin,
            self._draw_content_check,
            self._draw_ready,
        ]
        if self._step < len(draw_fn):
            draw_fn[self._step](surface, w, h, CONTENT_Y)

    # Step 0 ──────────────────────────────────────────────────────────────────
    def _draw_welcome(self, surface, w, h, y0):
        title = fm.render("Welcome to Sports Car GT", 52, theme.GOLD,
                           bold=True, shadow=True, shadow_offset=3)
        surface.blit(title, (w // 2 - title.get_width() // 2, y0 + 40))

        lines = [
            "This launcher uses Assetto Corsa as its physics and graphics engine.",
            "It takes about 2 minutes to get everything configured.",
            "",
            "You'll need:",
            "  ·  Assetto Corsa installed via Steam",
            "  ·  The GT car and track mods (we'll show you which ones)",
            "  ·  Steam running in the background when you race",
        ]
        y = y0 + 150
        for line in lines:
            col = theme.GRAY if not line.startswith("  ·") else theme.SILVER
            ls = fm.render(line, 20, col)
            surface.blit(ls, (w // 2 - ls.get_width() // 2, y))
            y += ls.get_height() + (10 if line else 18)

    # Step 1 ──────────────────────────────────────────────────────────────────
    def _draw_find_ac(self, surface, w, h, y0):
        title = fm.render("Step 1 — Find Assetto Corsa", 36, theme.GOLD, bold=True)
        surface.blit(title, (80, y0 + 20))

        y = y0 + 90
        if self._ac_detected and os.path.isfile(os.path.join(self._ac_detected, "acs.exe")):
            tick = fm.render("✓  Found:", 22, theme.GREEN)
            surface.blit(tick, (80, y))
            path_s = fm.render(self._ac_detected, 18, theme.WHITE)
            surface.blit(path_s, (80, y + tick.get_height() + 6))
            y += 80
        else:
            miss = fm.render("✗  Assetto Corsa could not be auto-detected", 20, theme.AMBER)
            surface.blit(miss, (80, y))
            y += 50

        # Manual path input
        lbl = fm.render("Installation path  (e.g. C:\\Steam\\steamapps\\common\\assettocorsa)", 15, theme.GRAY_DIM)
        surface.blit(lbl, (80, y + 180))

        path_rect = pygame.Rect(80, y + 200, 880, 40)
        bg = theme.ACCENT_DIM if self._editing_path else theme.BG_PANEL
        pygame.draw.rect(surface, bg, path_rect)
        pygame.draw.rect(surface, theme.GOLD if self._editing_path else theme.BORDER, path_rect, 1)
        cursor = "|" if self._editing_path and int(pygame.time.get_ticks() / 500) % 2 == 0 else ""
        display = self._ac_path[-60:] + cursor if len(self._ac_path) > 60 else self._ac_path + cursor
        ps = fm.render(display or "Click to type path...", 16,
                        theme.WHITE if self._ac_path else theme.GRAY_DIM)
        surface.blit(ps, (path_rect.x + 10, path_rect.centery - ps.get_height() // 2))

        # Auto-detect button
        detect_rect = pygame.Rect(975, y + 200, 200, 40)
        pygame.draw.rect(surface, theme.BG_PANEL, detect_rect)
        pygame.draw.rect(surface, theme.BORDER, detect_rect, 1)
        ds = fm.render("AUTO-DETECT", 16, theme.WHITE)
        surface.blit(ds, (detect_rect.centerx - ds.get_width() // 2,
                           detect_rect.centery - ds.get_height() // 2))

        # Click handling uses these — the box's y shifts depending on whether
        # AC was auto-detected, so the hit-test rects must track the drawn ones.
        self._path_rect = path_rect
        self._detect_rect = detect_rect

        hint = fm.render("Click the path box to type manually, or click AUTO-DETECT", 14, theme.GRAY_DIM)
        surface.blit(hint, (80, y + 250))

    # Step 2 ──────────────────────────────────────────────────────────────────
    def _draw_install_plugin(self, surface, w, h, y0):
        title = fm.render("Step 2 — Install Bridge Plugin", 36, theme.GOLD, bold=True)
        surface.blit(title, (80, y0 + 20))

        desc_lines = [
            "The SCGT Bridge is a small plugin installed into Assetto Corsa.",
            "It captures real-time race telemetry and full grid results for SCGT to display.",
            "It runs invisibly inside AC — you will never see it during a race.",
        ]
        y = y0 + 90
        for line in desc_lines:
            ls = fm.render(line, 18, theme.GRAY)
            surface.blit(ls, (80, y))
            y += ls.get_height() + 8
        y += 30

        if self._plugin_status == "installing":
            dots = "." * (int(self._anim_t * 3) % 4)
            msg = fm.render("Installing{}".format(dots), 28, theme.ACCENT)
            surface.blit(msg, (80, y))
        elif self._plugin_status == "ok":
            ok = fm.render("✓  Plugin installed successfully", 28, theme.GREEN, bold=True)
            surface.blit(ok, (80, y))
            y += 50
            detail = fm.render(
                "Plugin location: {}".format(
                    os.path.join(find_ac_docs(), "apps", "python", "scgt_bridge")
                ), 14, theme.GRAY_DIM
            )
            surface.blit(detail, (80, y))
        elif self._plugin_status == "error":
            err = fm.render("⚠  Plugin install failed — you can continue, but results may be incomplete",
                             20, theme.AMBER)
            surface.blit(err, (80, y))
            y += 36
            if self._plugin_error:
                es = fm.render(self._plugin_error[:80], 14, theme.RED)
                surface.blit(es, (80, y))

    # Step 3 ──────────────────────────────────────────────────────────────────
    def _draw_content_check(self, surface, w, h, y0):
        title = fm.render("Step 3 — Content Check", 36, theme.GOLD, bold=True)
        surface.blit(title, (80, y0 + 20))

        if not self._content_checked:
            dots = "." * (int(self._anim_t * 3) % 4)
            if cfg.BUNDLE_MODS and self._bundle_phase == "installing":
                label = self._bundle_progress or "Preparing"
                msg = fm.render("Installing base pack — {}{}".format(label, dots), 24, theme.ACCENT)
            else:
                msg = fm.render("Scanning AC content{}".format(dots), 26, theme.ACCENT)
            surface.blit(msg, (80, y0 + 100))
            return

        installed_c = len(self._installed_cars)
        total_c     = installed_c + len(self._missing_cars)
        installed_t = len(self._installed_tracks)
        total_t     = installed_t + len(self._missing_tracks)

        y = y0 + 90
        car_col  = theme.GREEN if not self._missing_cars else theme.AMBER
        trk_col  = theme.GREEN if not self._missing_tracks else theme.AMBER

        cs = fm.render("Cars:    {}/{}  installed".format(installed_c, total_c), 24, car_col)
        ts = fm.render("Tracks:  {}/{}  installed".format(installed_t, total_t), 24, trk_col)
        surface.blit(cs, (80, y));  y += cs.get_height() + 10
        surface.blit(ts, (80, y));  y += ts.get_height() + 24

        if cfg.BUNDLE_MODS and self._bundle_errors:
            for err in self._bundle_errors[:3]:
                es = fm.render("⚠ {}".format(err), 13, theme.AMBER)
                surface.blit(es, (80, y)); y += es.get_height() + 2
            y += 8

        if not self._missing_cars and not self._missing_tracks:
            all_ok = fm.render("✓  All content is installed — you are ready to race!", 26, theme.GREEN, bold=True)
            surface.blit(all_ok, (80, y))
            return

        # Show missing items in two columns
        guide_btn_rect = pygame.Rect(80, y, 300, 40)
        pygame.draw.rect(surface, theme.ACCENT_DIM, guide_btn_rect)
        pygame.draw.rect(surface, theme.ACCENT, guide_btn_rect, 1)
        gb = fm.render("VIEW INSTALL GUIDE  ▶", 16, theme.WHITE)
        surface.blit(gb, (guide_btn_rect.centerx - gb.get_width() // 2,
                           guide_btn_rect.centery - gb.get_height() // 2))

        # Store rect for click handling
        self._guide_btn_rect = guide_btn_rect

        y += 56
        panel = pygame.Rect(80, y, w - 160, h - y - 90)
        theme.draw_panel(surface, panel, alpha=180)

        ix, iy = panel.x + 14, panel.y + 12
        miss_hdr = fm.render("Missing content:", 15, theme.GRAY_DIM)
        surface.blit(miss_hdr, (ix, iy)); iy += miss_hdr.get_height() + 6

        for car in self._missing_cars[:14]:
            row = fm.render("  ✗ [{}] {}".format(car["class"], car["display_name"]), 14, theme.AMBER)
            surface.blit(row, (ix, iy)); iy += row.get_height() + 2
            if iy > panel.bottom - 30:
                more = fm.render("  ... and more — see Install Guide", 13, theme.GRAY_DIM)
                surface.blit(more, (ix, iy))
                break
        for track in self._missing_tracks[:4]:
            row = fm.render("  ✗ [Track] {}".format(track["display_name"]), 14, theme.AMBER)
            if iy < panel.bottom - 20:
                surface.blit(row, (ix, iy)); iy += row.get_height() + 2

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._btn_next:
            self._btn_next.handle_event(event)
        if self._btn_back and self._step > 0:
            self._btn_back.handle_event(event)

        if self._step == 1:
            self._handle_path_input(event)

        if self._step == 3:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if hasattr(self, "_guide_btn_rect") and self._guide_btn_rect.collidepoint(event.pos):
                    from screens.content_guide_screen import ContentGuideScreen
                    self.push(ContentGuideScreen(
                        missing_cars=self._missing_cars,
                        missing_tracks=self._missing_tracks,
                        on_recheck=self._run_content_check,
                    ))

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self._step == 0:
                self._skip_wizard()

    # Step 4 ──────────────────────────────────────────────────────────────────
    def _draw_ready(self, surface, w, h, y0):
        title = fm.render("You're all set!", 52, theme.GOLD, bold=True, shadow=True)
        surface.blit(title, (w // 2 - title.get_width() // 2, y0 + 50))

        lines = []
        if self._missing_cars or self._missing_tracks:
            lines = [
                "Some content mods are not yet installed — those cars and tracks",
                "will be shown as unavailable until you install them.",
                "",
                "You can view the install guide from Options → Content Guide.",
                "",
                "Click FINISH to start racing with your installed content.",
            ]
        else:
            lines = [
                "All content is installed and ready.",
                "",
                "Click FINISH to go to the main menu.",
            ]
        y = y0 + 180
        for line in lines:
            ls = fm.render(line, 20, theme.GRAY if line else theme.WHITE)
            surface.blit(ls, (w // 2 - ls.get_width() // 2, y))
            y += ls.get_height() + (8 if line else 16)
