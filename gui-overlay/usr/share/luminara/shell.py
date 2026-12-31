#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================
# Luminara UI - shell graphique de Luminara OS (Pixel 9 Pro)
# Design original (c) projet Luminara - pas une copie d'iOS.
# Rendu : pygame/SDL2 plein ecran (kmsdrm sur le telephone).
# Tactile : evenements FINGER SDL + souris pour les tests.
# ============================================================
import os, sys, time, math, subprocess, glob

# ---- driver video : kmsdrm sur le telephone, dummy en tests --
if "SDL_VIDEODRIVER" not in os.environ:
    os.environ["SDL_VIDEODRIVER"] = "kmsdrm"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
try:
    import numpy as np
except Exception:
    np = None

# ============================================================
# constantes & theme
# ============================================================
FPS = 30
APP_NAME = "Luminara OS"
APP_VERSION = "0.2"

COL_BG0 = (16, 10, 34)       # haut du wallpaper
COL_BG1 = (58, 24, 100)      # milieu
COL_BG2 = (8, 6, 18)         # bas
COL_CARD = (255, 255, 255, 22)
COL_CARD_HI = (255, 255, 255, 40)
COL_TEXT = (245, 243, 255)
COL_TEXT_DIM = (188, 184, 210)
COL_ACCENTS = {              # accents choisis dans Reglages
    "lumen":  (120, 130, 255), "corail": (255, 110, 92),
    "menthe": (60, 210, 160),  "ambre": (255, 180, 60),
}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
        "aout", "septembre", "octobre", "novembre", "decembre"]

# ============================================================
# infos systeme (lues dans sysfs, valeurs de repli en tests)
# ============================================================
def _read(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return default

def _first_dir(pattern):
    g = sorted(glob.glob(pattern))
    return g[0] if g else None

class Sys:
    @staticmethod
    def battery():
        base = _first_dir("/sys/class/power_supply/battery*")
        if base:
            cap = _read(base + "/capacity")
            if cap:
                return int(cap), _read(base + "/status", "Inconnu").lower()
        return 86, "simule"

    @staticmethod
    def backlight():
        d = _first_dir("/sys/class/backlight/*")
        if not d:
            return None
        cur = _read(d + "/brightness")
        mx = _read(d + "/max_brightness")
        try:
            return d, int(cur), int(mx)
        except Exception:
            return d, 0, 1

    @staticmethod
    def set_backlight(pct):
        bl = Sys.backlight()
        if not bl or not bl[0]:
            return False
        d, _, mx = bl
        try:
            with open(d + "/brightness", "w") as f:
                f.write(str(max(1, int(mx * pct / 100.0))))
            return True
        except Exception:
            return False

    @staticmethod
    def uptime():
        try:
            with open("/proc/uptime") as f:
                return int(float(f.read().split()[0]))
        except Exception:
            return 0

    @staticmethod
    def kernel():
        return _read("/proc/sys/kernel/osrelease", "?")

    @staticmethod
    def wifi():
        # interface wlan presente ?
        try:
            return os.path.isdir("/sys/class/net/wlan0")
        except Exception:
            return False

    @staticmethod
    def set_power(mode):
        for cmd in (["/sbin/reboot", "-f"] if mode == "reboot" else ["/sbin/poweroff", "-f"],
                    ["/bin/busybox", mode]):
            try:
                subprocess.Popen(cmd)
                return
            except Exception:
                pass

# ============================================================
# police : DejaVu sur le telephone, freesansbold integre en tests
# ============================================================
_regulars = ["/usr/share/fonts/dejavu/DejaVuSans.ttf",
             "/usr/share/fonts/TTF/DejaVuSans.ttf"]
_bolds = ["/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"]
_font_cache = {}
def _pick(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None

def font(px, bold=False):
    px = max(8, int(px))
    key = (px, bold)
    if key not in _font_cache:
        path = _pick(_bolds if bold else _regulars)
        _font_cache[key] = pygame.font.Font(path, px) if path \
            else pygame.font.Font(None, int(px * 1.25))
    return _font_cache[key]

# ============================================================
# helpers dessin
# ============================================================
def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3

def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)

def rrect(surf, rect, color, radius, width=0):
    pygame.draw.rect(surf, color, rect, width, border_radius=int(radius))

def alpha_card(surf, rect, alpha, radius):
    card = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    rrect(card, (0, 0, rect[2], rect[3]), (255, 255, 255, alpha), radius)
    surf.blit(card, rect[:2])

def text(surf, s, pos, px, color=COL_TEXT, bold=False, anchor="topleft"):
    img = font(px, bold).render(s, True, color)
    r = img.get_rect(**{anchor: pos})
    surf.blit(img, r)
    return r

def vgrad(size, c0, c1):
    w, h = size
    s = pygame.Surface(size)
    if np is not None:
        a = np.linspace(0, 1, h).reshape(h, 1, 1)
        col = (np.array(c0) * (1 - a) + np.array(c1) * a)
        arr = np.repeat(col, w, axis=1).astype(np.uint8)
        s = pygame.surfarray.make_surface(arr.transpose(1, 0, 2))
    else:
        for y in range(h):
            t = y / max(1, h - 1)
            c = tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
            pygame.draw.line(s, c, (0, y), (w, y))
    return s

def make_wallpaper(W, H):
    """Fond : degrade sombre + halos lumen discrets (original)."""
    s = vgrad((W, H), COL_BG0, COL_BG1)
    bottom = vgrad((W, int(H * 0.55)), (0, 0, 0), COL_BG2)
    s.blit(bottom, (0, H - int(H * 0.55)),
           special_flags=pygame.BLEND_RGBA_SUB)
    for (cx, cy, r, col, amp) in (
            (int(W * 0.85), int(H * 0.12), int(W * 0.34), (120, 80, 220), 26),
            (int(W * 0.05), int(H * 0.42), int(W * 0.30), (50, 110, 200), 22),
            (int(W * 0.60), int(H * 0.92), int(W * 0.36), (190, 60, 130), 18)):
        glow = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
        steps = 40
        for i in range(steps, 0, -1):
            rr = int(r * i / steps)
            pygame.draw.circle(glow, (col[0], col[1], col[2],
                                      int(amp / steps)), (r, r), rr)
        s.blit(glow, (cx - r, cy - r), special_flags=pygame.BLEND_RGB_ADD)
    return s

def grad_round_icon(size, c0, c1, radius=None):
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    r = radius if radius else int(size * 0.26)
    for i in range(size):
        t = i / max(1, size - 1)
        c = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
        pygame.draw.line(s, (*c, 255), (0, i), (size, i))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    rrect(mask, (0, 0, size, size), (255, 255, 255, 255), r)
    s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return s

# ============================================================
# icones originales (glyphes geometriques, aucun asset copie)
# ============================================================
def draw_glyph_settings(s, sz):
    col = (255, 255, 255)
    m = int(sz * 0.26)
    for i, yf in enumerate((0.30, 0.50, 0.70)):
        y = int(sz * yf)
        r = int(sz * 0.055)
        pygame.draw.line(s, col, (m, y), (sz - m, y), max(2, int(sz * 0.035)))
        kx = int(sz * (0.62, 0.38, 0.55)[i])
        pygame.draw.circle(s, (20, 14, 40), (kx, y), int(r * 1.9))
        pygame.draw.circle(s, col, (kx, y), int(r * 1.9), max(2, int(sz * 0.035)))

def draw_glyph_clock(s, sz):
    col = (255, 255, 255)
    c = sz // 2
    r = int(sz * 0.30)
    pygame.draw.circle(s, col, (c, c), r, max(2, int(sz * 0.045)))
    a = -math.radians(40)
    pygame.draw.line(s, col, (c, c),
                     (c + int(r * 0.72 * math.sin(a)), c - int(r * 0.72 * math.cos(a))),
                     max(2, int(sz * 0.05)))
    a = -math.radians(115)
    pygame.draw.line(s, col, (c, c),
                     (c + int(r * 0.5 * math.sin(a)), c - int(r * 0.5 * math.cos(a))),
                     max(2, int(sz * 0.05)))

def draw_glyph_calc(s, sz):
    col = (255, 255, 255)
    g = sz * 0.22
    for ix in range(3):
        for iy in range(3):
            x = int(sz * 0.30 + ix * g)
            y = int(sz * 0.30 + iy * g)
            if (ix + iy) % 2 == 0:
                pygame.draw.line(s, col, (x - int(g * 0.18), y),
                                 (x + int(g * 0.18), y), max(2, int(sz * 0.04)))
            else:
                pygame.draw.line(s, col, (x, y - int(g * 0.18)),
                                 (x, y + int(g * 0.18)), max(2, int(sz * 0.04)))

def draw_glyph_terminal(s, sz):
    col = (255, 255, 255)
    t = max(3, int(sz * 0.055))
    x0, y0 = int(sz * 0.28), int(sz * 0.38)
    pygame.draw.line(s, col, (x0, y0), (x0 + int(sz * 0.14), y0 + int(sz * 0.12)), t)
    pygame.draw.line(s, col, (x0 + int(sz * 0.14), y0 + int(sz * 0.12)),
                     (x0, y0 + int(sz * 0.24)), t)
    y = int(sz * 0.66)
    pygame.draw.line(s, col, (int(sz * 0.40), y), (int(sz * 0.62), y), t)

def draw_glyph_info(s, sz):
    col = (255, 255, 255)
    c = sz // 2
    pygame.draw.circle(s, col, (c, int(sz * 0.34)), max(2, int(sz * 0.045)))
    pygame.draw.line(s, col, (c, int(sz * 0.46)), (c, int(sz * 0.72)),
                     max(2, int(sz * 0.055)))

def draw_glyph_wall(s, sz):
    col = (255, 255, 255)
    t = max(2, int(sz * 0.045))
    for i, xf in enumerate((0.32, 0.52, 0.72)):
        x = int(sz * xf)
        h = int(sz * (0.16, 0.28, 0.40)[i])
        pygame.draw.line(s, col, (x, int(sz * 0.74) - h), (x, int(sz * 0.74)), t)
    pygame.draw.line(s, col, (int(sz * 0.24), int(sz * 0.74)),
                     (int(sz * 0.76), int(sz * 0.74)), t)

ICONS = {"settings": draw_glyph_settings, "clock": draw_glyph_clock,
         "calc": draw_glyph_calc, "terminal": draw_glyph_terminal,
         "about": draw_glyph_info, "gallery": draw_glyph_wall}

# ============================================================
# definitions des applications
# ============================================================
def app_defs(U):
    icon = int(64 * U)
    return [
        {"id": "settings", "name": "Reglages", "grad": ((90, 100, 240), (170, 80, 240))},
        {"id": "clock", "name": "Horloge", "grad": ((30, 40, 70), (60, 70, 120))},
        {"id": "calc", "name": "Calculette", "grad": ((240, 130, 60), (250, 90, 60))},
        {"id": "terminal", "name": "Terminal", "grad": ((30, 150, 110), (20, 90, 130))},
        {"id": "about", "name": "A propos", "grad": ((70, 80, 110), (110, 60, 150))},
    ]

# ============================================================
# widgets
# ============================================================
class Slider:
    def __init__(self, x, y, w, h, value=50.0):
        self.rect = pygame.Rect(x, y, w, h)
        self.value = value
        self.active = False

    def set_from_pos(self, px):
        self.value = max(0.0, min(100.0, (px - self.rect.x) / max(1, self.rect.w) * 100))

    def hit(self, pos):
        r = self.rect.inflate(0, int(self.rect.h * 2))
        return r.collidepoint(pos)

class Toggle:
    def __init__(self, x, y, w, state=False):
        self.w = w
        self.h = int(w * 0.6)
        self.rect = pygame.Rect(x, y, w, self.h)
        self.state = state

    def flip(self):
        self.state = not self.state
        return self.state

# ============================================================
# clavier AZERTY a l'ecran (original)
# ============================================================
KB_ROWS = [["a", "z", "e", "r", "t", "y", "u", "i", "o", "p"],
           ["q", "s", "d", "f", "g", "h", "j", "k", "l", "m"],
           ["w", "x", "c", "v", "b", "n", "."]]

# ============================================================
# application principale
# ============================================================
class LuminaraUI:
    def __init__(self, headless=False):
        pygame.init()
        pygame.display.set_caption("Luminara")
        info = pygame.display.Info()
        if headless:
            self.W, self.H = 720, 1600
        else:
            try:
                modes = pygame.display.list_modes()
                if modes:
                    self.W, self.H = modes[0]
                else:
                    self.W, self.H = 720, 1600
            except Exception:
                self.W, self.H = 720, 1600
        flags = pygame.FULLSCREEN if not headless else 0
        self.disp = pygame.display.set_mode((self.W, self.H), flags)
        self.U = self.H / 1600.0
        self.clock = pygame.time.Clock()
        self.fonts_px = None

        self.accents = list(COL_ACCENTS.keys())
        self.accent_name = self._load_pref("accent", "lumen")
        self.theme_dark = True
        self.volume = 60
        self.toggles = {"wifi": Sys.wifi(), "avion": False,
                        "rotation": False, "torche": False}

        self.wall = make_wallpaper(self.W, self.H)
        self.apps = app_defs(self.U)
        self.icon_size = int(64 * self.U)
        self.icons = {}
        self._build_icons()

        # etat
        self.screen = "lock"          # lock | home | app-id
        self.app = None
        self.app_p = 0.0              # 0 ferme -> 1 ouverte
        self.app_closing = False
        self.unlock_p = 0.0
        self.unlock_target = 0.0
        self.cc_p = 0.0               # centre de controle
        self.cc_target = 0.0
        self.shade_p = 0.0
        self.shade_target = 0.0
        self.power_p = 0.0
        self.power_target = 0.0
        self.kb = {"open": False, "shift": False, "digits": False,
                   "buf": "", "page": None}
        self.page = 0
        self.settings_page = None     # None = liste, sinon detail
        self.calc = {"cur": "0", "acc": None, "op": None, "fresh": True}
        self.term = {"lines": ["Luminara terminal - /bin/sh"],
                     "cwd": "/"}
        self.drag = None
        self.tb_backlight = None
        self.last_t = time.time()

        self._build_cc()
        self._build_shade()

    # ---------- preferences (persistees dans /run ou /tmp) ----
    def _pref_path(self):
        for d in ("/run/luminara", "/tmp"):
            if os.path.isdir(d) and os.access(d, os.W_OK):
                return os.path.join(d, "luminara-ui.pref")
        return "/tmp/luminara-ui.pref"

    def _load_pref(self, key, default):
        try:
            with open(self._pref_path()) as f:
                for line in f:
                    if line.startswith(key + "="):
                        return line.strip().split("=", 1)[1]
        except Exception:
            pass
        return default

    def _save_pref(self, key, val):
        try:
            path = self._pref_path()
            lines = []
            if os.path.exists(path):
                with open(path) as f:
                    lines = [l for l in f if not l.startswith(key + "=")]
            lines.append(f"{key}={val}\n")
            with open(path, "w") as f:
                f.writelines(lines)
        except Exception:
            pass

    # ---------- icones ----------
    def _build_icons(self):
        sz = self.icon_size
        for a in self.apps:
            ic = grad_round_icon(sz, *a["grad"])
            ICONS[a["id"]](ic, sz)
            self.icons[a["id"]] = ic

    # ---------- centre de controle (tuiles pre-rendues) ------
    def _build_cc(self):
        U = self.U
        self.cc_tile_r = int(46 * U)
        self.cc_tiles = [
            ("wifi", "Wi-Fi", 0, 0), ("avion", "Mode avion", 1, 0),
            ("rotation", "Rotation", 0, 1), ("torche", "Torche", 1, 1),
        ]
        self.cc_sliders = [
            Slider(0, 0, 0, 0, 72), Slider(0, 0, 0, 0, self.volume)]
        self.cc_labels = ("Luminosite", "Volume")

    def _build_shade(self):
        self.shade_rects = []

    # ============================================================
    # boucle principale
    # ============================================================
    def run(self):
        running = True
        while running:
            dt = time.time() - self.last_t
            self.last_t = time.time()
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                 pygame.MOUSEMOTION):
                    self.on_pointer(ev)
                elif ev.type in (pygame.FINGERDOWN, pygame.FINGERUP,
                                 pygame.FINGERMOTION):
                    x, y = ev.x * self.W, ev.y * self.H
                    fake = {"FINGERDOWN": pygame.MOUSEBUTTONDOWN,
                            "FINGERUP": pygame.MOUSEBUTTONUP,
                            "FINGERMOTION": pygame.MOUSEMOTION}[ev.type]
                    fake_ev = pygame.event.Event(fake, pos=(int(x), int(y)),
                                                 buttons=(1,))
                    self.on_pointer(fake_ev)
            self.step(dt)
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)
        pygame.quit()

    # ---------- gestion du doigt ----------
    def on_pointer(self, ev):
        pos = getattr(ev, "pos", (0, 0))
        down = ev.type == pygame.MOUSEBUTTONDOWN
        up = ev.type == pygame.MOUSEBUTTONUP
        move = ev.type == pygame.MOUSEMOTION
        pressed = getattr(ev, "buttons", (0, 0, 0))
        if move and not (pressed and pressed[0]):
            return

        if down:
            self.drag = {"x0": pos[0], "y0": pos[1], "x": pos[0], "y": pos[1]}
            self.tap(pos)
        elif move and self.drag:
            self.drag["x"], self.drag["y"] = pos
            self.drag_move(pos)
        elif up and self.drag:
            self.drag_end(pos)

    def tap(self, pos):
        x, y = pos
        U = self.U
        # overlays ouverts d'abord
        if self.power_p > 0.5:
            for r, act in self.power_rects:
                if r.collidepoint(pos):
                    if act == "reboot":
                        Sys.set_power("reboot")
                    elif act == "off":
                        Sys.set_power("poweroff")
                    self.power_target = 0
            return
        if self.cc_p > 0.5:
            self.cc_tap(pos)
            return
        if self.shade_p > 0.5:
            self.shade_target = 0
            return
        if self.kb["open"]:
            if self.kb_tap(pos):
                return
        if self.screen == "lock":
            return
        if self.screen == "home":
            # dock + grille
            for r, aid in self.home_hits:
                if r.collidepoint(pos):
                    self.open_app(aid)
                    return
            n = 1 + len(self.apps) // 8
            y_dot = self.H - int(96 * U)
            for i in range(n):
                r = pygame.Rect(0, 0, int(18 * U), int(18 * U))
                r.center = (int(self.W / 2 + (i - (n - 1) / 2) * 26 * U), y_dot)
                if r.collidepoint(pos):
                    self.page = i
                    return
        else:
            self.app_tap(pos)

    def drag_move(self, pos):
        x0, y0 = self.drag["x0"], self.drag["y0"]
        dx, dy = pos[0] - x0, pos[1] - y0
        U = self.U
        top = y0 < int(52 * U)
        if self.screen == "lock" and y0 > self.H * 0.62 and dy < 0:
            self.unlock_target = min(1.0, -dy / (self.H * 0.42))
            return
        if self.cc_p > 0 or self.shade_p > 0 or top:
            if x0 < self.W * 0.45:
                self.shade_target = max(0.0, min(1.0, dy / (self.H * 0.62)))
                self.shade_p = max(self.shade_p, self.shade_target) \
                    if self.shade_p > 0 else self.shade_target
            else:
                self.cc_target = max(0.0, min(1.0, dy / (self.H * 0.66)))
                self.cc_p = max(self.cc_p, self.cc_target) \
                    if self.cc_p > 0 else self.cc_target
            return
        if self.screen == "home" and abs(dx) > abs(dy):
            self.drag["page_dx"] = dx
        if self.screen != "home" and self.screen != "lock" \
                and y0 > self.H - int(30 * U) and dy < 0:
            self.app_closing = True

    def drag_end(self, pos):
        d = self.drag
        self.drag = None
        dy = pos[1] - d["y0"]
        dx = pos[0] - d["x0"]
        U = self.U
        if self.unlock_target > 0.15 or (self.screen == "lock" and dy < -self.H * 0.18):
            if self.unlock_target > 0.55 or dy < -self.H * 0.30:
                self.screen = "home"
                self.unlock_target = 0.0
            else:
                self.unlock_target = 0.0
        if self.cc_target > 0:
            self.cc_target = 1.0 if (self.cc_target > 0.5 or dy < -80) else 0.0
            if self.cc_target == 0 and self.cc_p < 0.35:
                self.cc_p = 0.0
            return
        if self.shade_target > 0:
            self.shade_target = 1.0 if (self.shade_target > 0.5 or dy > 80) else 0.0
            if self.shade_target == 0 and self.shade_p < 0.35:
                self.shade_p = 0.0
            return
        if self.screen == "home" and abs(dx) > self.W * 0.22:
            self.page = max(0, min(1 + len(self.apps) // 8 - 1,
                                   self.page + (-1 if dx > 0 else 1)))
        if self.app_closing:
            self.app_closing = False
            self.close_app()

    # ---------- animations ----------
    def step(self, dt):
        sp = min(1.0, dt * 6.5)
        self.cc_p += (self.cc_target - self.cc_p) * sp
        self.shade_p += (self.shade_target - self.shade_p) * sp
        self.power_p += (self.power_target - self.power_p) * sp
        self.unlock_p += (self.unlock_target - self.unlock_p) * min(1.0, dt * 9)
        if self.app is not None:
            tgt = 0.0 if self.app_closing else 1.0
            self.app_p += (tgt - self.app_p) * min(1.0, dt * 7.5)
            if self.app_closing and self.app_p < 0.02:
                self.app = None
                self.app_closing = False
                self.app_p = 0.0

    # ---------- ouverture / fermeture apps ----------
    def open_app(self, aid):
        self.app = aid
        self.app_p = 0.0
        self.app_closing = False
        self.settings_page = None
        if aid == "terminal":
            self.kb.update({"open": True, "buf": "", "page": "terminal"})

    def close_app(self):
        if self.app:
            self.app_closing = True
            self.kb["open"] = False

    # ============================================================
    # rendu
    # ============================================================
    def draw(self):
        s = self.disp
        U = self.U
        s.blit(self.wall, (0, 0))
        if self.screen == "lock":
            self.draw_lock(s, self.unlock_p)
        else:
            self.draw_home(s)
            if self.app and self.app_p > 0.01:
                self.draw_app(s)
        self.draw_statusbar(s)
        if self.shade_p > 0.01:
            self.draw_shade(s)
        if self.cc_p > 0.01:
            self.draw_cc(s)
        if self.power_p > 0.01:
            self.draw_power(s)
        if self.kb["open"] and self.app == "terminal" and self.app_p > 0.6:
            self.draw_keyboard(s)

    # ---------- status bar ----------
    def draw_statusbar(self, s):
        U = self.U
        cap, st = Sys.battery()
        t = time.localtime()
        col = COL_TEXT
        text(s, time.strftime("%H:%M"), (int(28 * U), int(14 * U)),
             int(16 * U), col, True)
        x = self.W - int(28 * U)
        # wifi
        if self.toggles["wifi"] and not self.toggles["avion"]:
            cx, cy = x - int(10 * U), int(22 * U)
            for i, rr in enumerate((9, 6, 3)):
                r = int(rr * U)
                pygame.draw.arc(s, col, (cx - r, cy - r, 2 * r, 2 * r),
                                math.radians(-140), math.radians(-40), 2)
        # batterie
        bw, bh = int(25 * U), int(12 * U)
        bx = x - bw
        by = int(16 * U)
        rrect(s, (bx, by, bw, bh), (255, 255, 255, 90), int(3 * U), 1)
        fw = int((bw - 4) * cap / 100.0)
        cfill = (90, 230, 140) if st in ("charging", "full", "charge") else \
            ((255, 190, 80) if cap <= 20 else (240, 240, 250))
        if fw > 2:
            rrect(s, (bx + 2, by + 2, fw, bh - 4), cfill, int(2 * U))
        rrect(s, (bx + bw + 1, by + bh // 2 - int(3 * U), int(2.5 * U), int(6 * U)),
              (255, 255, 255, 120), int(1 * U))

    # ---------- lock screen ----------
    def draw_lock(self, s, p):
        U = self.U
        t = time.localtime()
        yoff = int(ease_out(p) * self.H * 0.35)
        if p >= 0.999:
            return
        lock = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        date = f"{JOURS[t.tm_wday].capitalize()} {t.tm_mday} {MOIS[t.tm_mon - 1]}"
        text(lock, date, (self.W // 2, int(140 * U) + yoff), int(22 * U),
             COL_TEXT_DIM, anchor="midtop")
        text(lock, time.strftime("%H:%M"), (self.W // 2, int(180 * U) + yoff),
             int(96 * U), COL_TEXT, True, anchor="midtop")
        cap, st = Sys.battery()
        info = f"{cap} %  ·  {st}"
        text(lock, info, (self.W // 2, int(320 * U) + yoff), int(17 * U),
             COL_TEXT_DIM, anchor="midtop")
        # icone "lune lumen" originale : croissant + etoile
        cx, cy, r = self.W // 2, int(430 * U), int(34 * U)
        pygame.draw.circle(lock, (255, 224, 150), (cx, cy), r)
        pygame.draw.circle(lock, (int(COL_BG1[0]), int(COL_BG1[1]), int(COL_BG1[2])),
                           (cx - int(r * 0.42), cy - int(r * 0.2)), int(r * 0.86))
        alpha_card(lock, (self.W // 2 - int(110 * U), int(560 * U) + yoff,
                          int(220 * U), int(40 * U)), 36, int(20 * U))
        text(lock, "Glissez vers le haut", (self.W // 2, int(580 * U) + yoff),
             int(15 * U), COL_TEXT_DIM, anchor="center")
        hi_y = self.H - int(26 * U) + yoff
        rrect(lock, (self.W // 2 - int(65 * U), hi_y, int(130 * U), int(5 * U)),
              (255, 255, 255, 150), int(2.5 * U))
        s.blit(lock, (0, 0))

    # ---------- home ----------
    def draw_home(self, s):
        U = self.U
        self.home_hits = []
        per_page = 8
        pages = 1 + (len(self.apps) - 1) // per_page
        page = max(0, min(self.page, pages - 1))
        dx_anim = -self.drag.get("page_dx", 0) * 0.25 if self.drag else 0
        base_x = int(44 * U)
        cols, rows = 4, 2
        cell_w = (self.W - 2 * base_x) / cols
        top0 = int(210 * U)
        row_h = int(150 * U)
        for pi in range(pages):
            px = (pi - page) * self.W + dx_anim
            for idx in range(per_page):
                ai = pi * per_page + idx
                if ai >= len(self.apps):
                    break
                a = self.apps[ai]
                col_i, row_i = idx % cols, idx // cols
                ix = int(base_x + col_i * cell_w + cell_w / 2 - self.icon_size / 2 + px)
                iy = top0 + row_i * row_h
                s.blit(self.icons[a["id"]], (ix, iy))
                text(s, a["name"], (ix + self.icon_size // 2, iy + self.icon_size + int(8 * U)),
                     int(13 * U), COL_TEXT, anchor="midtop")
                self.home_hits.append((pygame.Rect(ix, iy, self.icon_size, self.icon_size),
                                       a["id"]))
        # widget horloge analogique (page 1)
        if page == 0:
            self.draw_clock_widget(s, int(self.W * 0.5), int(96 * U), int(52 * U))
        # dock
        dock_y = self.H - int(158 * U)
        alpha_card(s, (int(20 * U), dock_y, self.W - int(40 * U), int(112 * U)),
                   26, int(34 * U))
        dock = ["settings", "clock", "calc", "terminal"]
        dw = (self.W - int(40 * U)) / len(dock)
        for i, aid in enumerate(dock):
            a = next(x for x in self.apps if x["id"] == aid)
            ix = int(20 * U + i * dw + dw / 2 - self.icon_size * 0.52)
            iy = dock_y + (int(112 * U) - self.icon_size * 0) // 2
            sz = int(self.icon_size * 0.82)
            ic = pygame.transform.smoothscale(self.icons[aid], (sz, sz))
            s.blit(ic, (ix, dock_y + (int(112 * U) - sz) // 2))
            self.home_hits.append((pygame.Rect(ix, dock_y, sz, sz), aid))
        # dots de page
        n = pages
        y_dot = self.H - int(96 * U)
        for i in range(n):
            c = (int(self.W / 2 + (i - (n - 1) / 2) * 26 * U), y_dot)
            r = int(3.5 * U) if i != page else int(4.5 * U)
            pygame.draw.circle(s, (255, 255, 255, 230) if i == page else
                               (255, 255, 255, 90), c, r)
        # home indicator
        rrect(s, (self.W // 2 - int(65 * U), self.H - int(26 * U),
                  int(130 * U), int(5 * U)), (255, 255, 255, 150), int(2.5 * U))

    def draw_clock_widget(self, s, cx, cy, r):
        pygame.draw.circle(s, (255, 255, 255, 30), (cx, cy), r + int(8 * self.U))
        self._clock_face(s, cx, cy, r)

    def _clock_face(self, s, cx, cy, r):
        t = time.localtime()
        pygame.draw.circle(s, (250, 250, 255), (cx, cy), r, max(2, int(r * 0.10)))
        for i in range(12):
            a = math.radians(i * 30)
            x2, y2 = cx + int(0.86 * r * math.sin(a)), cy - int(0.86 * r * math.cos(a))
            x1, y1 = cx + int(0.78 * r * math.sin(a)), cy - int(0.78 * r * math.cos(a))
            pygame.draw.line(s, (200, 200, 220), (x1, y1), (x2, y2),
                             max(1, int(r * 0.05)))
        acc = COL_ACCENTS[self.accent_name]
        def hand(ang, ln, wdt, col):
            a = math.radians(ang)
            pygame.draw.line(s, col, (cx, cy),
                             (cx + int(ln * math.sin(a)), cy - int(ln * math.cos(a))), wdt)
        hand((t.tm_hour % 12) * 30 + t.tm_min * 0.5, 0.52 * r, max(2, int(r * 0.10)), (250, 250, 255))
        hand(t.tm_min * 6, 0.74 * r, max(2, int(r * 0.07)), (230, 230, 245))
        hand(t.tm_sec * 6, 0.80 * r, max(1, int(r * 0.04)), acc)
        pygame.draw.circle(s, acc, (cx, cy), max(2, int(r * 0.07)))

    # ---------- app plein ecran (transition zoom) ----------
    def draw_app(self, s):
        U = self.U
        p = ease_out(self.app_p)
        if p >= 0.999:
            surf = pygame.Surface((self.W, self.H))
            self._app_content(surf, self.app)
            s.blit(surf, (0, 0))
            return
        pw, ph = int(self.W * (0.86 + 0.14 * p)), int(self.H * (0.86 + 0.14 * p))
        surf = pygame.Surface((pw, ph))
        self._app_content(surf, self.app)
        surf.set_alpha(int(255 * min(1.0, p * 1.6)))
        px, py = (self.W - pw) // 2, (self.H - ph) // 2
        tmp = pygame.Surface((pw, ph), pygame.SRCALPHA)
        tmp.blit(surf, (0, 0))
        tmp.fill((255, 255, 255, 0))
        rrect_mask = pygame.Surface((pw, ph), pygame.SRCALPHA)
        rrect(rrect_mask, (0, 0, pw, ph), (255, 255, 255, 255), int(44 * U))
        tmp.blit(rrect_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(tmp, (px, py))

    def _app_content(self, surf, aid):
        surf.blit(vgrad((surf.get_width(), surf.get_height()), (12, 9, 28), (24, 14, 44)), (0, 0))
        U = self.U
        if aid == "settings":
            self.app_settings(surf)
        elif aid == "clock":
            self.app_clock(surf)
        elif aid == "calc":
            self.app_calc(surf)
        elif aid == "terminal":
            self.app_terminal(surf)
        elif aid == "about":
            self.app_about(surf)

    def app_tap(self, pos):
        U = self.U
        if self.app == "settings":
            self.settings_tap(pos)
        elif self.app == "calc":
            self.calc_tap(pos)
        elif self.app == "terminal" and self.kb["open"]:
            self.kb_tap(pos)

    # ---------- app : reglages ----------
    def app_settings(self, s):
        U = self.U
        W = self.W
        acc = COL_ACCENTS[self.accent_name]
        if self.settings_page is None:
            y = int(120 * U)
            text(s, "Reglages", (int(32 * U), int(56 * U)), int(34 * U), COL_TEXT, True)
            sections = [
                ("about", "A propos", "Luminara OS " + APP_VERSION),
                ("display", "Affichage", "Luminosite, accent"),
                ("sound", "Son", "Volume"),
                ("battery", "Batterie", ""),
                ("network", "Reseau", "Wi-Fi, mode avion"),
                ("system", "Systeme", "Redemarrer, eteindre"),
            ]
            for key, name, sub in sections:
                alpha_card(s, (int(20 * U), y, W - int(40 * U), int(96 * U)), 22, int(24 * U))
                text(s, name, (int(44 * U), y + int(18 * U)), int(19 * U), COL_TEXT, True)
                if sub:
                    text(s, sub, (int(44 * U), y + int(56 * U)), int(14 * U), COL_TEXT_DIM)
                pygame.draw.circle(s, acc, (W - int(56 * U), y + int(48 * U)), int(5 * U))
                self.settings_hits = getattr(self, "settings_hits", {})
                self.settings_hits[key] = pygame.Rect(int(20 * U), y, W - int(40 * U), int(96 * U))
                y += int(112 * U)
        else:
            self.settings_detail(s, self.settings_page)

    def settings_detail(self, s, page):
        U = self.U
        W = self.W
        acc = COL_ACCENTS[self.accent_name]
        self.settings_hits = {}
        # bouton retour
        r = pygame.Rect(int(20 * U), int(48 * U), int(90 * U), int(52 * U))
        alpha_card(s, r, 30, int(16 * U))
        text(s, "< Retour", (r.centerx, r.centery), int(16 * U), COL_TEXT, True, anchor="center")
        self.settings_hits["__back"] = r
        y = int(140 * U)
        if page == "display":
            text(s, "Affichage", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(70 * U)
            bl = Sys.backlight()
            ok = bl is not None
            sl = self.cc_sliders[0]
            sl.rect = pygame.Rect(int(40 * U), y, W - int(80 * U), int(18 * U))
            self._draw_slider(s, sl, "Luminosite" + ("" if ok else " (non supporte ici)"))
            y += int(90 * U)
            text(s, "Couleur d'accent", (int(40 * U), y), int(18 * U), COL_TEXT, True)
            y += int(44 * U)
            for i, name in enumerate(self.accents):
                cx = int(W * (0.5 + (i - 1.5) * 0.19))
                c = COL_ACCENTS[name]
                pygame.draw.circle(s, c, (cx, y + int(20 * U)), int(22 * U))
                if name == self.accent_name:
                    pygame.draw.circle(s, COL_TEXT, (cx, y + int(20 * U)),
                                       int(22 * U), int(3 * U))
                self.settings_hits["accent:" + name] = \
                    pygame.Rect(cx - int(24 * U), y, int(48 * U), int(40 * U))
            y += int(70 * U)
        elif page == "sound":
            text(s, "Son", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(70 * U)
            sl = self.cc_sliders[1]
            sl.rect = pygame.Rect(int(40 * U), y, W - int(80 * U), int(18 * U))
            self._draw_slider(s, sl, "Volume general")
            y += int(60 * U)
            text(s, "Le son du modem n'est pas encore pris en charge",
                 (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(50 * U)
        elif page == "battery":
            cap, st = Sys.battery()
            text(s, "Batterie", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(80 * U)
            text(s, f"{cap} %", (int(40 * U), y), int(64 * U), COL_TEXT, True)
            y += int(90 * U)
            up = Sys.uptime()
            text(s, "Statut : " + st, (int(40 * U), y), int(18 * U), COL_TEXT_DIM)
            y += int(40 * U)
            text(s, f"Allumee depuis {up // 3600} h {up % 3600 // 60} min",
                 (int(40 * U), y), int(18 * U), COL_TEXT_DIM)
            y += int(60 * U)
        elif page == "network":
            text(s, "Reseau", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(70 * U)
            for name, key in (("Wi-Fi", "wifi"), ("Mode avion", "avion")):
                alpha_card(s, (int(40 * U), y, W - int(80 * U), int(76 * U)), 22, int(20 * U))
                text(s, name, (int(60 * U), y + int(26 * U)), int(18 * U), COL_TEXT)
                tg = Toggle(W - int(140 * U), y + int(20 * U), int(64 * U),
                            self.toggles[key])
                self._draw_toggle(s, tg)
                self.settings_hits["toggle:" + key] = pygame.Rect(
                    W - int(150 * U), y, int(100 * U), int(76 * U))
                y += int(92 * U)
            if self.toggles["avion"]:
                text(s, "Mode avion : les radios sont coupees", (int(40 * U), y),
                     int(14 * U), COL_TEXT_DIM)
            else:
                text(s, "Wi-Fi : module Broadcom non charge sur ce boot",
                     (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(50 * U)
        elif page == "system":
            text(s, "Systeme", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(70 * U)
            for name, act in (("Redemarrer", "reboot"), ("Eteindre", "off")):
                alpha_card(s, (int(40 * U), y, W - int(80 * U), int(76 * U)), 26, int(20 * U))
                text(s, name, (int(60 * U), y + int(26 * U)), int(18 * U),
                     (255, 130, 120) if act == "off" else COL_TEXT, True)
                self.settings_hits["sys:" + act] = pygame.Rect(
                    int(40 * U), y, W - int(80 * U), int(76 * U))
                y += int(92 * U)
            y += int(10 * U)
            text(s, "Kernel " + Sys.kernel(), (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(34 * U)
            text(s, f"Ecran {self.W}x{self.H} - caiman", (int(40 * U), y),
                 int(14 * U), COL_TEXT_DIM)
            y += int(40 * U)
        elif page == "about":
            text(s, "A propos", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(80 * U)
            rows = [("Systeme", f"{APP_NAME} {APP_VERSION}"),
                    ("Appareil", "Google Pixel 9 Pro (caiman)"),
                    ("Kernel", Sys.kernel()),
                    ("Interface", "Luminara UI (pygame/SDL2)"),
                    ("Allumee depuis", f"{Sys.uptime() // 60} min")]
            for k, v in rows:
                text(s, k, (int(40 * U), y), int(15 * U), COL_TEXT_DIM)
                text(s, v, (int(40 * U), y + int(28 * U)), int(17 * U), COL_TEXT, True)
                y += int(66 * U)

    def settings_tap(self, pos):
        hits = getattr(self, "settings_hits", {})
        for key, r in hits.items():
            if r.collidepoint(pos):
                if key == "__back":
                    self.settings_page = None
                elif key.startswith("accent:"):
                    self.accent_name = key.split(":", 1)[1]
                    self._save_pref("accent", self.accent_name)
                elif key.startswith("toggle:"):
                    k = key.split(":", 1)[1]
                    self.toggles[k] = not self.toggles[k]
                    if k == "avion" and self.toggles[k]:
                        self.toggles["wifi"] = False
                elif key.startswith("sys:"):
                    a = key.split(":", 1)[1]
                    self.power_target = 1 if a == "off" else 1
                    Sys.set_power(a)
                else:
                    self.settings_page = key
                return

    def _draw_slider(self, s, sl, label):
        U = self.U
        acc = COL_ACCENTS[self.accent_name]
        text(s, label, (sl.rect.x, sl.rect.y - int(30 * U)), int(15 * U), COL_TEXT_DIM)
        r = sl.rect
        rrect(s, r, (255, 255, 255, 36), int(r.h / 2))
        fw = int(r.w * sl.value / 100.0)
        if fw > r.h:
            rrect(s, (r.x, r.y, fw, r.h), acc, int(r.h / 2))
        cx = int(r.x + fw)
        pygame.draw.circle(s, (255, 255, 255), (cx, r.y + r.h // 2), int(r.h * 0.85))
        pygame.draw.circle(s, acc, (cx, r.y + r.h // 2), int(r.h * 0.85), int(2 * U))

    def _draw_toggle(self, s, tg):
        acc = COL_ACCENTS[self.accent_name]
        r = tg.rect
        rrect(s, r, acc if tg.state else (255, 255, 255, 40), int(r.h / 2))
        kx = r.right - r.h // 2 if tg.state else r.x + r.h // 2
        pygame.draw.circle(s, (255, 255, 255), (kx, r.centery), int(r.h * 0.42))

    # ---------- app : horloge ----------
    def app_clock(self, s):
        U = self.U
        t = time.localtime()
        r = int(120 * U)
        cx, cy = self.W // 2, int(300 * U)
        self._clock_face(s, cx, cy, r)
        text(s, time.strftime("%H:%M:%S"), (self.W // 2, cy + r + int(60 * U)),
             int(52 * U), COL_TEXT, True, anchor="midtop")
        date = f"{JOURS[t.tm_wday].capitalize()} {t.tm_mday} {MOIS[t.tm_mon - 1]} {t.tm_year}"
        text(s, date, (self.W // 2, cy + r + int(130 * U)), int(19 * U),
             COL_TEXT_DIM, anchor="midtop")

    # ---------- app : calculette ----------
    def app_calc(self, s):
        U = self.U
        W = self.W
        cur = self.calc["cur"]
        text(s, cur[-12:], (W - int(40 * U), int(200 * U)), int(56 * U),
             COL_TEXT, True, anchor="topright")
        self.calc_hits = {}
        keys = [("C", "("), (")", "/"), ("7", "8"), ("9", "*"),
                ("4", "5"), ("6", "-"), ("1", "2"), ("3", "+"),
                ("0", "."), ("=", "=")]
        # grille 5 lignes x 2 colonnes de paires = 4 colonnes reelles
        rows = [["C", "(", ")", "/"],
                ["7", "8", "9", "*"],
                ["4", "5", "6", "-"],
                ["1", "2", "3", "+"],
                ["0", ".", "=", "="]]
        gx = int(28 * U)
        gy = int(300 * U)
        bw = (W - 2 * gx - 3 * int(16 * U)) / 4
        bh = int(96 * U)
        for ry, row in enumerate(rows):
            for rx, k in enumerate(row):
                r = pygame.Rect(int(gx + rx * (bw + 16 * U)), gy + ry * (bh + int(14 * U)),
                                int(bw), bh)
                is_op = k in "+-*/"
                is_eq = k == "="
                col = (90, 95, 120) if k in "()" else \
                    (COL_ACCENTS[self.accent_name] if is_op or is_eq else (44, 44, 62))
                if k == "=" and rx == 3 and ry == 4:
                    col = COL_ACCENTS[self.accent_name]
                rrect(s, r, col, int(24 * U))
                text(s, k, (r.centerx, r.centery), int(30 * U),
                     COL_TEXT, True, anchor="center")
                self.calc_hits[(ry, rx)] = (r, k)
        text(s, "Luminara Calc", (int(32 * U), int(120 * U)), int(16 * U), COL_TEXT_DIM)

    def calc_tap(self, pos):
        for (r, k) in self.calc_hits.values():
            if r.collidepoint(pos):
                c = self.calc
                if k == "C":
                    c.update({"cur": "0", "acc": None, "op": None, "fresh": True})
                elif k in "+-*/":
                    if c["acc"] is None:
                        c["acc"] = float(c["cur"])
                    elif c["op"] and not c["fresh"]:
                        c["acc"] = self._calc_apply(c["acc"], float(c["cur"]), c["op"])
                    c["op"] = k
                    c["fresh"] = True
                elif k == "=":
                    if c["op"] is not None and not c["fresh"]:
                        res = self._calc_apply(c["acc"], float(c["cur"]), c["op"])
                        c["cur"] = self._calc_fmt(res)
                        c.update({"acc": None, "op": None, "fresh": True})
                else:
                    if c["fresh"]:
                        c["cur"] = "" if k != "." else "0."
                        c["fresh"] = False
                    if k == "." and "." in c["cur"]:
                        return
                    c["cur"] = (c["cur"] + k) if c["cur"] != "0" or k == "." else k
                    if c["cur"] == "":
                        c["cur"] = "0"
                return

    @staticmethod
    def _calc_apply(a, b, op):
        try:
            return {"+": a + b, "-": a - b, "*": a * b, "/": (a / b if b else 0)}[op]
        except Exception:
            return 0

    @staticmethod
    def _calc_fmt(v):
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return f"{v:.10g}"

    # ---------- app : terminal ----------
    def app_terminal(self, s):
        U = self.U
        W = self.W
        text(s, "Terminal", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
        y = int(120 * U)
        lh = int(26 * U)
        max_lines = int((self.H - int(420 * U)) / lh)
        for line in self.term["lines"][-max_lines:]:
            text(s, line[:46], (int(24 * U), y), int(14 * U), (210, 230, 210))
            y += lh
        prompt = "$ " + self.kb["buf"]
        if int(time.time() * 2) % 2:
            prompt += "_"
        text(s, prompt, (int(24 * U), self.H - int(330 * U)), int(16 * U), COL_TEXT, True)

    def kb_tap(self, pos):
        U = self.U
        kb_y = self.H - int(300 * U)
        if pos[1] < kb_y:
            if self.app == "terminal":
                self.kb["open"] = False
            return True
        acc = COL_ACCENTS[self.accent_name]
        row_h = int(64 * U)
        W = self.W
        for ri, row in enumerate(KB_ROWS):
            n = len(row)
            kw = min(int(58 * U), (W - int(16 * U)) // n - int(6 * U))
            total = n * kw + (n - 1) * int(6 * U)
            x0 = (W - total) // 2
            y = kb_y + ri * row_h
            for ci, ch in enumerate(row):
                r = pygame.Rect(x0 + ci * (kw + int(6 * U)), y, kw, int(56 * U))
                if r.collidepoint(pos):
                    c = ch.upper() if self.kb["shift"] else ch
                    self.kb["buf"] += c
                    self.kb["shift"] = False
                    return True
        # rangee speciale : 123 | espace | maj | effacer | entree
        y = kb_y + 3 * row_h
        r = pygame.Rect(int(12 * U), y, int(96 * U), int(56 * U))
        if r.collidepoint(pos):
            self.kb["digits"] = not self.kb["digits"]
            return True
        r2 = pygame.Rect(int(120 * U), y, W - int(330 * U), int(56 * U))
        if r2.collidepoint(pos):
            self.kb["buf"] += " "
            return True
        r3 = pygame.Rect(W - int(200 * U), y, int(88 * U), int(56 * U))
        if r3.collidepoint(pos):
            self.kb["shift"] = not self.kb["shift"]
            return True
        r4 = pygame.Rect(W - int(104 * U), y, int(88 * U), int(56 * U))
        if r4.collidepoint(pos):
            self.kb["buf"] = self.kb["buf"][:-1]
            return True
        r5 = pygame.Rect(W - int(104 * U), y - row_h, int(88 * U), int(50 * U))
        if r5.collidepoint(pos):
            self._terminal_run(self.kb["buf"])
            return True
        return True

    def draw_keyboard(self, s):
        U = self.U
        kb_y = self.H - int(300 * U)
        acc = COL_ACCENTS[self.accent_name]
        panel = pygame.Surface((self.W, self.H - kb_y), pygame.SRCALPHA)
        rrect(panel, (0, 0, self.W, self.H - kb_y), (30, 26, 52, 235), int(30 * U))
        s.blit(panel, (0, kb_y))
        W = self.W
        row_h = int(64 * U)
        for ri, row in enumerate(KB_ROWS):
            n = len(row)
            kw = min(int(58 * U), (W - int(16 * U)) // n - int(6 * U))
            total = n * kw + (n - 1) * int(6 * U)
            x0 = (W - total) // 2
            y = kb_y + ri * row_h
            for ci, ch in enumerate(row):
                r = pygame.Rect(x0 + ci * (kw + int(6 * U)), y, kw, int(56 * U))
                c = ch.upper() if self.kb["shift"] else ch
                rrect(s, r, (70, 66, 100), int(12 * U))
                text(s, c, (r.centerx, r.centery), int(20 * U), COL_TEXT, True, anchor="center")
        y = kb_y + 3 * row_h
        rrect(s, (int(12 * U), y, int(96 * U), int(56 * U)), (70, 66, 100), int(12 * U))
        text(s, "123" if not self.kb["digits"] else "abc",
             ((int(60 * U)), y + int(28 * U)), int(15 * U), COL_TEXT, True, anchor="center")
        r2 = pygame.Rect(int(120 * U), y, W - int(330 * U), int(56 * U))
        rrect(s, r2, (52, 48, 82), int(12 * U))
        text(s, "espace", (r2.centerx, r2.centery), int(16 * U), COL_TEXT, anchor="center")
        r3 = pygame.Rect(W - int(200 * U), y, int(88 * U), int(56 * U))
        rrect(s, r3, acc if self.kb["shift"] else (70, 66, 100), int(12 * U))
        text(s, "MAJ", (r3.centerx, r3.centery), int(15 * U), COL_TEXT, True, anchor="center")
        r4 = pygame.Rect(W - int(104 * U), y, int(88 * U), int(56 * U))
        rrect(s, r4, (70, 66, 100), int(12 * U))
        text(s, "<x", (r4.centerx, r4.centery), int(15 * U), COL_TEXT, True, anchor="center")
        r5 = pygame.Rect(W - int(104 * U), y - row_h, int(88 * U), int(50 * U))
        rrect(s, r5, acc, int(12 * U))
        text(s, "OK", (r5.centerx, r5.centery), int(16 * U), COL_TEXT, True, anchor="center")

    def _terminal_run(self, cmd):
        if not cmd.strip():
            return
        self.term["lines"].append("$ " + cmd)
        self.kb["buf"] = ""
        try:
            out = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True,
                                 text=True, timeout=8)
            res = (out.stdout + out.stderr).strip() or "(aucune sortie)"
            self.term["lines"].extend(res.split("\n")[-60:])
        except Exception as e:
            self.term["lines"].append("erreur: " + str(e))

    # ---------- app : a propos ----------
    def app_about(self, s):
        self.settings_detail(s, "about")

    # ---------- centre de controle ----------
    def cc_tap(self, pos):
        U = self.U
        acc = COL_ACCENTS[self.accent_name]
        for key, label, col_i, row_i in self.cc_tiles:
            cx = int(self.W * (0.32 if col_i == 0 else 0.68))
            cy = int(self.cc_top + (self.cc_tile_r * 2.5) * row_i + self.cc_tile_r)
            r = pygame.Rect(cx - self.cc_tile_r, cy - self.cc_tile_r,
                            2 * self.cc_tile_r, 2 * self.cc_tile_r)
            if r.collidepoint(pos):
                if key == "wifi":
                    if self.toggles["avion"]:
                        self.toggles["avion"] = False
                    self.toggles["wifi"] = not self.toggles["wifi"]
                else:
                    self.toggles[key] = not self.toggles[key]
                return
        for i, sl in enumerate(self.cc_sliders):
            if sl.hit(pos):
                sl.set_from_pos(pos[0])
                if i == 0:
                    Sys.set_backlight(sl.value)
                else:
                    self.volume = int(sl.value)
                return
        for r, act in self.cc_bottom:
            if r.collidepoint(pos):
                if act == "power":
                    self.power_target = 1.0
                elif act == "settings":
                    self.cc_target = 0
                    self.open_app("settings")
                elif act == "lock":
                    self.cc_target = 0
                    self.screen = "lock"
                    self.app = None
                return

    def draw_cc(self, s):
        U = self.U
        acc = COL_ACCENTS[self.accent_name]
        p = ease_out(self.cc_p)
        h = int(self.H * 0.62 * p)
        panel = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        rrect(panel, (int(10 * U), 0, self.W - int(20 * U), h), (26, 20, 48, 235),
              int(40 * U))
        s.blit(panel, (0, 0))
        if p < 0.45:
            return
        top = int(64 * U)
        self.cc_top = top
        t = time.localtime()
        text(s, time.strftime("%H:%M"), (int(40 * U), top), int(20 * U), COL_TEXT, True)
        for key, label, col_i, row_i in self.cc_tiles:
            cx = int(self.W * (0.32 if col_i == 0 else 0.68))
            cy = top + int(self.cc_tile_r * 2.5) * row_i + self.cc_tile_r
            on = self.toggles[key]
            r = self.cc_tile_r
            tile = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
            pygame.draw.circle(tile, acc if on else (255, 255, 255, 42),
                               (r, r), r)
            self._cc_glyph(tile, key, on)
            s.blit(tile, (cx - r, cy - r))
            text(s, label, (cx, cy + r + int(8 * U)), int(12 * U),
                 COL_TEXT if on else COL_TEXT_DIM, anchor="midtop")
        # sliders
        sy = top + int(self.cc_tile_r * 5.2)
        for i, sl in enumerate(self.cc_sliders):
            sl.rect = pygame.Rect(int(48 * U), sy + i * int(64 * U),
                                  self.W - int(96 * U), int(18 * U))
            self._draw_slider(s, sl, self.cc_labels[i])
        # rangee du bas
        self.cc_bottom = []
        by = sy + int(140 * U)
        items = [("power", "Eteindre"), ("settings", "Reglages"), ("lock", "Verrouiller")]
        bw = (self.W - int(80 * U)) / len(items)
        for i, (act, label) in enumerate(items):
            r = pygame.Rect(int(40 * U + i * bw), by, int(bw - 16 * U), int(56 * U))
            alpha_card(s, r, 30, int(18 * U))
            text(s, label, (r.centerx, r.centery), int(14 * U), COL_TEXT, True, anchor="center")
            self.cc_bottom.append((r, act))

    def _cc_glyph(self, s, key, on):
        r = s.get_width() // 2
        col = (255, 255, 255) if not on else (255, 255, 255)
        if key == "wifi":
            for i, rr in enumerate((0.62, 0.42, 0.22)):
                rad = int(r * rr)
                pygame.draw.arc(s, col, (r - rad, r - rad, 2 * rad, 2 * rad),
                                math.radians(-135), math.radians(-45),
                                max(2, int(r * 0.09)))
            pygame.draw.circle(s, col, (r, r), max(2, int(r * 0.09)))
        elif key == "avion":
            pygame.draw.polygon(s, col, [(r, int(r * 0.18)), (int(r * 0.82), r),
                                         (r, int(r * 1.6)), (int(r * 1.18), r)])
        elif key == "rotation":
            pygame.draw.arc(s, col, (int(r * 0.3), int(r * 0.3), r, r),
                            math.radians(30), math.radians(300), max(2, int(r * 0.1)))
            pygame.draw.polygon(s, col, [(int(r * 1.45), int(r * 0.55)),
                                         (int(r * 1.65), int(r * 0.85)),
                                         (int(r * 1.3), int(r * 0.85))])
        elif key == "torche":
            pygame.draw.polygon(s, col, [(int(r * 0.72), int(r * 0.2)),
                                         (int(r * 1.28), int(r * 0.2)),
                                         (int(r * 1.15), int(r * 0.55)),
                                         (int(r * 1.15), int(r * 1.0)),
                                         (int(r * 0.85), int(r * 1.0)),
                                         (int(r * 0.85), int(r * 0.55))])

    # ---------- volet notifications ----------
    def draw_shade(self, s):
        U = self.U
        p = ease_out(self.shade_p)
        h = int(self.H * 0.46 * p)
        panel = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        rrect(panel, (int(10 * U), 0, self.W - int(20 * U), h), (26, 20, 48, 235),
              int(40 * U))
        s.blit(panel, (0, 0))
        if p < 0.45:
            return
        cap, st = Sys.battery()
        y = int(70 * U)
        text(s, "Notifications", (int(40 * U), y), int(24 * U), COL_TEXT, True)
        y += int(64 * U)
        alpha_card(s, (int(40 * U), y, self.W - int(80 * U), int(84 * U)), 26, int(22 * U))
        text(s, "Aucune notification", (int(64 * U), y + int(32 * U)), int(17 * U),
             COL_TEXT_DIM)
        y += int(110 * U)
        alpha_card(s, (int(40 * U), y, self.W - int(80 * U), int(84 * U)), 26, int(22 * U))
        text(s, f"Batterie {cap} % ({st})", (int(64 * U), y + int(18 * U)), int(16 * U), COL_TEXT)
        text(s, f"Allumee depuis {Sys.uptime() // 60} min",
             (int(64 * U), y + int(50 * U)), int(14 * U), COL_TEXT_DIM)

    # ---------- menu puissance ----------
    def draw_power(self, s):
        U = self.U
        p = ease_out(self.power_p)
        veil = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, int(140 * p)))
        s.blit(veil, (0, 0))
        cw, ch = int(320 * U), int(300 * U)
        cx, cy = self.W // 2, self.H // 2
        panel = pygame.Surface((cw, ch), pygame.SRCALPHA)
        rrect(panel, (0, 0, cw, ch), (34, 26, 60, 245), int(36 * U))
        s.blit(panel, ((self.W - cw) // 2, int((self.H - ch) * (0.9 - 0.1 * p))))
        self.power_rects = []
        bx = (self.W - cw) // 2
        by = int((self.H - ch) * (0.9 - 0.1 * p)) + int(24 * U)
        text(s, "Eteindre Luminara ?", (bx + cw // 2, by), int(18 * U),
             COL_TEXT, True, anchor="midtop")
        y = by + int(70 * U)
        for act, label, col in (("off", "Eteindre", (200, 60, 60)),
                                ("reboot", "Redemarrer", COL_ACCENTS[self.accent_name]),
                                ("cancel", "Annuler", (90, 90, 120))):
            r = pygame.Rect(bx + int(24 * U), y, cw - int(48 * U), int(60 * U))
            rrect(s, r, col, int(18 * U))
            text(s, label, (r.centerx, r.centery), int(16 * U), COL_TEXT, True, anchor="center")
            self.power_rects.append((r, act))
            y += int(74 * U)

# ============================================================
# mode screenshots (tests headless)
# ============================================================
def screenshot(ui, name, out):
    s = ui.disp
    ui.wall = make_wallpaper(ui.W, ui.H)
    if name == "lock":
        ui.draw()
    elif name == "home":
        ui.screen = "home"
        ui.draw()
    elif name == "cc":
        ui.screen = "home"
        ui.cc_p = ui.cc_target = 1.0
        ui.draw()
    elif name == "shade":
        ui.screen = "home"
        ui.shade_p = ui.shade_target = 1.0
        ui.draw()
    elif name == "settings":
        ui.screen = "home"
        ui.open_app("settings")
        ui.app_p = 1.0
        ui.draw()
    elif name == "settings-display":
        ui.screen = "home"
        ui.open_app("settings")
        ui.app_p = 1.0
        ui.settings_page = "display"
        ui.draw()
    elif name == "calc":
        ui.screen = "home"
        ui.open_app("calc")
        ui.app_p = 1.0
        ui.draw()
    elif name == "clock":
        ui.screen = "home"
        ui.open_app("clock")
        ui.app_p = 1.0
        ui.draw()
    elif name == "terminal":
        ui.screen = "home"
        ui.open_app("terminal")
        ui.app_p = 1.0
        ui.term["lines"].append("$ uname -a")
        ui.term["lines"].append("Linux caiman 6.1-gki #1 SMP aarch64")
        ui.draw()
    elif name == "power":
        ui.screen = "home"
        ui.power_p = ui.power_target = 1.0
        ui.draw()
    pygame.image.save(s, out)
    print("shot:", out)

def main():
    if "--shot" in sys.argv:
        i = sys.argv.index("--shot")
        name = sys.argv[i + 1]
        out = sys.argv[i + 2] if len(sys.argv) > i + 2 else f"/tmp/{name}.png"
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        ui = LuminaraUI(headless=True)
        screenshot(ui, name, out)
        return
    LuminaraUI().run()

if __name__ == "__main__":
    main()
