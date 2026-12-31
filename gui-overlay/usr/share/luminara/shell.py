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
APP_VERSION = "0.3"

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

def glass_card(surf, rect, radius, alpha=44):
    """Carte 'Lumen Glass' originale : translucide, liseré clair,
    reflet spéculaire en haut — aucun asset repris d'ailleurs."""
    x, y, w, h = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    if w <= 0 or h <= 0:
        return
    card = pygame.Surface((w, h), pygame.SRCALPHA)
    rrect(card, (0, 0, w, h), (255, 255, 255, alpha), radius)
    # reflet doux en haut-gauche
    refl = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(refl, (255, 255, 255, 26),
                        (-int(w * 0.25), -int(h * 0.55), int(w * 0.9), int(h * 0.75)))
    card.blit(refl, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    # ligne de lumière supérieure
    inset = min(int(radius), w // 3)
    for i in range(3):
        pygame.draw.line(card, (255, 255, 255, max(0, 90 - i * 30)),
                         (inset + i * 2, 1 + i), (w - inset - i * 2, 1 + i), 1)
    # bordure fine translucide
    pygame.draw.rect(card, (255, 255, 255, 60), (0, 0, w, h), 1,
                     border_radius=int(radius))
    # masque arrondi (élimine les débordements du reflet)
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    rrect(mask, (0, 0, w, h), (255, 255, 255, 255), radius)
    card.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(card, (x, y))

def gloss_icon(ic):
    """Reflet verre leger sur une icone degradee (haut, en douceur)."""
    sz = ic.get_width()
    gloss = pygame.Surface((sz, sz), pygame.SRCALPHA)
    pygame.draw.ellipse(gloss, (255, 255, 255, 30),
                        (-int(sz * 0.20), -int(sz * 0.55),
                         int(sz * 1.0), int(sz * 0.80)))
    r = int(sz * 0.26)
    mask = pygame.Surface((sz, sz), pygame.SRCALPHA)
    rrect(mask, (0, 0, sz, sz), (255, 255, 255, 255), r)
    gloss.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    ic.blit(gloss, (0, 0))
    return ic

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

def draw_glyph_phone(s, sz):
    col = (255, 255, 255)
    t = max(3, int(sz * 0.09))
    # courbe du combine (oreille -> bouche) + embouts en losange
    pts = [(int(sz * 0.30), int(sz * 0.20)), (int(sz * 0.40), int(sz * 0.42)),
           (int(sz * 0.58), int(sz * 0.58)), (int(sz * 0.80), int(sz * 0.70))]
    for a, b in zip(pts, pts[1:]):
        pygame.draw.line(s, col, a, b, t)
    for (x, y) in pts:
        pygame.draw.circle(s, col, (x, y), t // 2)
    def diamond(cx, cy, r):
        pygame.draw.polygon(s, col, [(cx, cy - r), (cx + r, cy),
                                     (cx, cy + r), (cx - r, cy)])
    diamond(pts[0][0] - int(sz * 0.03), pts[0][1] - int(sz * 0.03), int(sz * 0.11))
    diamond(pts[-1][0] + int(sz * 0.03), pts[-1][1] + int(sz * 0.03), int(sz * 0.11))

def draw_glyph_messages(s, sz):
    col = (255, 255, 255)
    t = max(2, int(sz * 0.045))
    x0, y0 = int(sz * 0.22), int(sz * 0.26)
    w, h = int(sz * 0.56), int(sz * 0.42)
    pygame.draw.rect(s, col, (x0, y0, w, h), t, border_radius=int(sz * 0.12))
    pygame.draw.polygon(s, col, [(x0 + int(w * 0.2), y0 + h),
                                 (x0 + int(w * 0.45), y0 + h),
                                 (x0 + int(w * 0.2), y0 + h + int(sz * 0.14))])
    for i, xf in enumerate((0.35, 0.52, 0.69)):
        pygame.draw.circle(s, col, (x0 + int(w * xf), y0 + h // 2),
                           max(2, int(sz * 0.035)))

def draw_glyph_photos(s, sz):
    col = (255, 255, 255)
    t = max(2, int(sz * 0.045))
    x0, y0 = int(sz * 0.22), int(sz * 0.24)
    w, h = int(sz * 0.56), int(sz * 0.52)
    pygame.draw.rect(s, col, (x0, y0, w, h), t, border_radius=int(sz * 0.08))
    pygame.draw.circle(s, col, (x0 + int(w * 0.68), y0 + int(h * 0.30)),
                       max(2, int(sz * 0.05)))
    base = y0 + int(h * 0.82)
    pygame.draw.polygon(s, col, [(x0 + int(w * 0.10), base),
                                 (x0 + int(w * 0.42), y0 + int(h * 0.48)),
                                 (x0 + int(w * 0.62), base)])
    pygame.draw.polygon(s, col, [(x0 + int(w * 0.45), base),
                                 (x0 + int(w * 0.72), y0 + int(h * 0.58)),
                                 (x0 + int(w * 0.92), base)])

def draw_glyph_notes(s, sz):
    col = (255, 255, 255)
    t = max(2, int(sz * 0.045))
    x0, y0 = int(sz * 0.30), int(sz * 0.20)
    w, h = int(sz * 0.40), int(sz * 0.60)
    pygame.draw.rect(s, col, (x0, y0, w, h), t, border_radius=int(sz * 0.06))
    for i, yf in enumerate((0.35, 0.52, 0.69)):
        pygame.draw.line(s, col, (x0 + int(w * 0.18), y0 + int(h * yf)),
                         (x0 + int(w * (0.82 if i < 2 else 0.58)),
                          y0 + int(h * yf)), max(2, int(sz * 0.04)))

def draw_glyph_weather(s, sz):
    col = (255, 255, 255)
    t = max(2, int(sz * 0.05))
    cx, cy = int(sz * 0.36), int(sz * 0.36)
    r = int(sz * 0.12)
    pygame.draw.circle(s, col, (cx, cy), r, t)
    for a_deg in (0, 60, 120, 180, 240, 300):
        a = math.radians(a_deg)
        pygame.draw.line(s, col,
                         (cx + int((r + sz * 0.04) * math.cos(a)),
                          cy + int((r + sz * 0.04) * math.sin(a))),
                         (cx + int((r + sz * 0.09) * math.cos(a)),
                          cy + int((r + sz * 0.09) * math.sin(a))), t)
    # petit nuage en bas a droite
    nx, ny = int(sz * 0.58), int(sz * 0.68)
    pygame.draw.circle(s, col, (nx, ny), int(sz * 0.10))
    pygame.draw.circle(s, col, (nx + int(sz * 0.11), ny - int(sz * 0.03)), int(sz * 0.13))
    pygame.draw.circle(s, col, (nx + int(sz * 0.23), ny + int(sz * 0.01)), int(sz * 0.09))
    pygame.draw.rect(s, col, (nx - int(sz * 0.10), ny, int(sz * 0.43), int(sz * 0.10)))

def draw_glyph_android(s, sz):
    """Grille 2x2 de tuiles : représente les apps Android (pas de logo)."""
    col = (255, 255, 255)
    g = int(sz * 0.10)
    cell = int((sz - sz * 0.30 - g) / 2)
    x0 = int(sz * 0.15)
    y0 = int(sz * 0.15)
    for ix in range(2):
        for iy in range(2):
            pygame.draw.rect(s, col, (x0 + ix * (cell + g), y0 + iy * (cell + g),
                                      cell, cell), max(2, int(sz * 0.04)),
                             border_radius=int(cell * 0.25))

ICONS = {"settings": draw_glyph_settings, "clock": draw_glyph_clock,
         "calc": draw_glyph_calc, "terminal": draw_glyph_terminal,
         "about": draw_glyph_info, "gallery": draw_glyph_wall,
         "phone": draw_glyph_phone, "messages": draw_glyph_messages,
         "photos": draw_glyph_photos, "notes": draw_glyph_notes,
         "weather": draw_glyph_weather, "android": draw_glyph_android}

# ============================================================
# definitions des applications
# ============================================================
def app_defs(U):
    return [
        {"id": "phone", "name": "Telephone", "grad": ((40, 205, 115), (18, 150, 90))},
        {"id": "messages", "name": "Messages", "grad": ((60, 200, 120), (30, 170, 230))},
        {"id": "photos", "name": "Photos", "grad": ((250, 190, 70), (245, 120, 80))},
        {"id": "android", "name": "Android", "grad": ((60, 190, 170), (40, 160, 120))},
        {"id": "settings", "name": "Reglages", "grad": ((90, 100, 240), (170, 80, 240))},
        {"id": "clock", "name": "Horloge", "grad": ((30, 40, 70), (60, 70, 120))},
        {"id": "weather", "name": "Meteo", "grad": ((70, 140, 240), (90, 90, 230))},
        {"id": "notes", "name": "Notes", "grad": ((245, 200, 80), (240, 170, 60))},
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
KB_ROWS_DIGITS = [["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
                  ["-", "_", "/", ":", "@", ".", ",", "?", "!", "#"],
                  ["(", ")", "[", "]", "{", "}", "=", "+", "*"]]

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
        # nouvelles apps (Telephone / Messages / Photos / Notes / Android)
        self.phone = {"num": "", "calling": False, "name": "", "start": 0.0}
        self.msgs = {"thread": None, "threads": [
            {"name": "Alice", "time": "12:40", "msgs": [
                ("them", "Salut ! Tu as recu le nouveau Luminara ?"),
                ("me", "Oui, je teste l'interface en ce moment."),
                ("them", "Le centre de controle est top.")]},
            {"name": "Bureau", "time": "09:15", "msgs": [
                ("them", "Reunion decalee a 14 h.")]},
            {"name": "Famille", "time": "hier", "msgs": [
                ("them", "On se voit dimanche !")]},
        ]}
        self.photos = {"view": None, "items": [
            ("Lever de soleil", (250, 170, 80), (200, 80, 140), "sun"),
            ("Mer calme", (60, 140, 230), (30, 80, 180), "sea"),
            ("Montagne", (90, 90, 160), (40, 40, 90), "mount"),
            ("Ville la nuit", (60, 40, 110), (20, 16, 50), "city"),
            ("Foret", (60, 170, 100), (20, 90, 60), "mount"),
            ("Desert", (245, 190, 110), (220, 130, 70), "sun"),
            ("Lac", (80, 180, 220), (40, 110, 190), "sea"),
            ("Neige", (150, 170, 210), (90, 110, 170), "mount"),
            ("Coucher de lune", (70, 60, 140), (30, 28, 80), "sun"),
        ]}
        self.notes = {"view": None, "items": [
            ("Bienvenue sur Luminara OS",
             "Voici vos notes. Touchez Nouvelle note pour en creer une, puis ecrivez avec le clavier tactile."),
            ("Commandes utiles",
             "uname -a / dmesg / ip a - le Terminal les execute pour de vrai."),
            ("Android (Waydroid)",
             "Ouvrez l'app Android pour installer les images puis lancer vos applications Android."),
        ]}
        self.weather = {"ville": "Paris (reveil)", "temp": 12,
                        "desc": "Ensoleille", "mini": 7, "maxi": 17}
        self.quit_requested = False
        self.lock_hits = []
        self._build_photos()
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
            self.icons[a["id"]] = gloss_icon(ic)

    def _build_photos(self):
        """Miniatures procedurales (degrades + formes simples)."""
        sz = int(230 * self.U) or 230
        self.photo_thumbs = []
        for (title, c0, c1, kind) in self.photos["items"]:
            im = vgrad((sz, sz), c0, c1)
            w, h = sz, sz
            if kind == "sun":
                pygame.draw.circle(im, (255, 230, 160), (int(w * 0.68), int(h * 0.32)),
                                   int(sz * 0.13))
                pygame.draw.polygon(im, (30, 24, 60),
                                    [(0, h), (int(w * 0.45), int(h * 0.55)),
                                     (int(w * 0.75), h)])
            elif kind == "mount":
                pygame.draw.polygon(im, (245, 245, 255),
                                    [(int(w * 0.30), int(h * 0.18)),
                                     (int(w * 0.42), int(h * 0.32)),
                                     (int(w * 0.20), int(h * 0.32))])
                pygame.draw.polygon(im, (225, 225, 240),
                                    [(int(w * 0.66), int(h * 0.26)),
                                     (int(w * 0.76), int(h * 0.38)),
                                     (int(w * 0.56), int(h * 0.38))])
                pygame.draw.polygon(im, (26, 22, 52),
                                    [(0, h), (int(w * 0.38), int(h * 0.42)),
                                     (int(w * 0.72), h)])
                pygame.draw.polygon(im, (40, 34, 76),
                                    [(int(w * 0.45), h), (int(w * 0.78), int(h * 0.52)),
                                     (w, h)])
            elif kind == "sea":
                pygame.draw.circle(im, (255, 240, 190), (int(w * 0.30), int(h * 0.26)),
                                   int(sz * 0.10))
                for i in range(5):
                    y = int(h * (0.60 + i * 0.08))
                    pygame.draw.line(im, (255, 255, 255, 160),
                                     (int(w * (0.15 + 0.06 * (i % 2))), y),
                                     (int(w * (0.55 + 0.05 * i)), y), 2)
            else:  # city
                import random
                rng = random.Random(hash(title) & 0xffff)
                x = 0
                while x < w:
                    bw = rng.randint(int(sz * 0.12), int(sz * 0.22))
                    bh = rng.randint(int(sz * 0.35), int(sz * 0.75))
                    pygame.draw.rect(im, (16, 12, 40), (x, h - bh, bw, bh))
                    for _ in range(6):
                        pygame.draw.circle(im, (255, 220, 130),
                                           (rng.randint(x + 3, x + bw - 3),
                                            rng.randint(h - bh + 4, h - 5)), 2)
                    x += bw + 2
            self.photo_thumbs.append(im)

    # ---------- bascule vers la session Android (Waydroid) ----
    def request_android(self):
        try:
            os.makedirs("/run/luminara", exist_ok=True)
            with open("/run/luminara/android-request", "w") as f:
                f.write("start\n")
        except Exception:
            pass
        self.quit_requested = True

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
            y_dot = self.H - int(178 * U)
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
        self.kb["open"] = False
        if aid == "terminal":
            self.kb.update({"open": True, "buf": "", "page": "terminal"})
        elif aid == "photos":
            self.photos["view"] = None
        elif aid == "notes":
            self.notes["view"] = None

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
        # barres de signal (modem) ou avion
        if self.toggles["avion"]:
            cxp, cyp = x - int(62 * U), int(22 * U)
            pygame.draw.polygon(s, col, [(cxp, cyp - int(11 * U)),
                                         (cxp + int(11 * U), cyp + int(8 * U)),
                                         (cxp, cyp + int(3 * U)),
                                         (cxp - int(11 * U), cyp + int(8 * U))])
        else:
            for i in range(4):
                bh2 = int((5 + i * 3) * U)
                pygame.draw.rect(s, col, (x - int(98 * U) + i * int(8 * U),
                                          int(28 * U) - bh2, int(4.5 * U), bh2),
                                 border_radius=int(1 * U))
        # wifi
        if self.toggles["wifi"] and not self.toggles["avion"]:
            cx, cy = x - int(42 * U), int(22 * U)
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
        """Verrouillage d'inspiration contemporaine (widgets glass,
        raccourcis bas) — mise en page originale Luminara."""
        U = self.U
        t = time.localtime()
        yoff = int(ease_out(p) * self.H * 0.35)
        if p >= 0.999:
            return
        lock = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        self.lock_hits = []
        # horloge + date (pseudo-3D : ombre douce)
        date = f"{JOURS[t.tm_wday].capitalize()} {t.tm_mday} {MOIS[t.tm_mon - 1]}"
        text(lock, date, (self.W // 2 + 2, int(122 * U) + yoff + 2), int(22 * U),
             (10, 8, 24), True, anchor="midtop")
        text(lock, date, (self.W // 2, int(122 * U) + yoff), int(22 * U),
             COL_TEXT, True, anchor="midtop")
        text(lock, time.strftime("%H:%M"), (self.W // 2 + 3, int(160 * U) + yoff + 3),
             int(104 * U), (10, 8, 24), True, anchor="midtop")
        text(lock, time.strftime("%H:%M"), (self.W // 2, int(160 * U) + yoff),
             int(104 * U), COL_TEXT, True, anchor="midtop")
        # deux widgets glass : meteo + batterie
        wy = int(340 * U) + yoff
        ww = int(self.W * 0.42)
        wl = int(24 * U)
        wr = self.W - wl - ww
        glass_card(lock, (wl, wy, ww, int(118 * U)), int(26 * U), 40)
        text(lock, self.weather["ville"], (wl + int(20 * U), wy + int(16 * U)),
             int(14 * U), COL_TEXT_DIM, True)
        text(lock, f"{self.weather['temp']}*", (wl + int(20 * U), wy + int(38 * U)),
             int(40 * U), COL_TEXT, True)
        text(lock, self.weather["desc"], (wl + int(20 * U), wy + int(88 * U)),
             int(14 * U), COL_TEXT)
        glass_card(lock, (wr, wy, ww, int(118 * U)), int(26 * U), 40)
        cap, st = Sys.battery()
        text(lock, "Batterie", (wr + int(20 * U), wy + int(16 * U)),
             int(14 * U), COL_TEXT_DIM, True)
        text(lock, f"{cap} %", (wr + int(20 * U), wy + int(38 * U)),
             int(40 * U), COL_TEXT, True)
        text(lock, st.capitalize(), (wr + int(20 * U), wy + int(88 * U)),
             int(14 * U), COL_TEXT)
        # carte notification
        ny = wy + int(140 * U)
        glass_card(lock, (wl, ny, self.W - 2 * wl, int(96 * U)), int(26 * U), 46)
        pygame.draw.circle(lock, (90, 210, 140), (wl + int(34 * U), ny + int(48 * U)),
                           int(15 * U))
        text(lock, "Messages", (wl + int(62 * U), ny + int(20 * U)), int(15 * U),
             COL_TEXT_DIM, True)
        text(lock, "Bienvenue sur Luminara OS !", (wl + int(62 * U), ny + int(44 * U)),
             int(17 * U), COL_TEXT, True)
        text(lock, "a l'instant", (self.W - wl - int(20 * U), ny + int(22 * U)),
             int(12 * U), COL_TEXT_DIM, anchor="topright")
        # raccourcis bas : torche (gauche) / appareil photo (droite)
        cy = self.H - int(120 * U) + yoff
        rr = int(34 * U)
        for cx, act, kind in ((int(70 * U), "torche", "flash"),
                              (self.W - int(70 * U), "camera", "cam")):
            btn = pygame.Surface((2 * rr, 2 * rr), pygame.SRCALPHA)
            pygame.draw.circle(btn, (255, 255, 255, 46), (rr, rr), rr)
            pygame.draw.circle(btn, (255, 255, 255, 70), (rr, rr), rr, 1)
            if kind == "flash":
                on = self.toggles.get("torche", False)
                pygame.draw.polygon(btn, (255, 214, 110) if on else (240, 240, 250),
                                    [(rr - int(rr * 0.28), int(rr * 0.45)),
                                     (rr + int(rr * 0.28), int(rr * 0.45)),
                                     (rr + int(rr * 0.45), int(rr * 0.80)),
                                     (rr - int(rr * 0.45), int(rr * 0.80))])
                pygame.draw.rect(btn, (255, 214, 110) if on else (240, 240, 250),
                                 (rr - int(rr * 0.20), int(rr * 0.78),
                                  int(rr * 0.40), int(rr * 0.34)))
            else:
                pygame.draw.rect(btn, (240, 240, 250),
                                 (rr - int(rr * 0.45), int(rr * 0.62),
                                  int(rr * 0.90), int(rr * 0.62)),
                                 border_radius=int(rr * 0.12))
                pygame.draw.circle(btn, (240, 240, 250), (rr, int(rr * 0.93)),
                                   int(rr * 0.20), 2)
            lock.blit(btn, (cx - rr, cy - rr))
            self.lock_hits.append((pygame.Rect(cx - rr - int(10 * U),
                                               cy - rr - int(10 * U),
                                               2 * rr + int(20 * U),
                                               2 * rr + int(20 * U)), act))
        text(lock, "Glissez vers le haut pour ouvrir",
             (self.W // 2, self.H - int(52 * U) + yoff), int(15 * U),
             COL_TEXT_DIM, anchor="center")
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
        glass_card(s, (int(20 * U), dock_y, self.W - int(40 * U), int(112 * U)),
                   int(34 * U), 34)
        dock = ["phone", "messages", "photos", "android"]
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
        y_dot = dock_y - int(20 * U)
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
        # fond : wallpaper assombri (rendu "verre dépoli" des cartes)
        surf.blit(self.wall, (0, 0))
        veil = pygame.Surface((surf.get_width(), surf.get_height()), pygame.SRCALPHA)
        veil.fill((10, 8, 26, 150))
        surf.blit(veil, (0, 0))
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
        elif aid == "phone":
            self.app_phone(surf)
        elif aid == "messages":
            self.app_messages(surf)
        elif aid == "photos":
            self.app_photos(surf)
        elif aid == "notes":
            self.app_notes(surf)
        elif aid == "weather":
            self.app_weather(surf)
        elif aid == "android":
            self.app_android(surf)

    def app_tap(self, pos):
        U = self.U
        if self.app == "settings":
            self.settings_tap(pos)
        elif self.app == "calc":
            self.calc_tap(pos)
        elif self.app == "phone":
            self.phone_tap(pos)
        elif self.app == "messages":
            self.messages_tap(pos)
        elif self.app == "photos":
            self.photos_tap(pos)
        elif self.app == "notes":
            self.notes_tap(pos)
        elif self.app == "android":
            self.android_tap(pos)
        elif self.kb["open"]:
            self.kb_tap(pos)

    # ---------- app : reglages ----------
    def _chip(self, s, x, y, sz, color, kind):
        """Tuile d'icone des reglages (glyphe simple, original)."""
        tile = grad_round_icon(int(sz), color, color)
        tile2 = pygame.Surface((int(sz), int(sz)), pygame.SRCALPHA)
        pygame.draw.rect(tile2, (*color, 255), (0, 0, int(sz), int(sz)),
                         border_radius=int(sz * 0.26))
        tile = gloss_icon(tile2)
        s.blit(tile, (int(x), int(y)))
        col = (255, 255, 255)
        cx, cy = x + sz // 2, y + sz // 2
        t = max(2, int(sz * 0.06))
        if kind == "info":
            pygame.draw.circle(s, col, (cx, y + int(sz * 0.32)), max(2, int(sz * 0.05)))
            pygame.draw.line(s, col, (cx, y + int(sz * 0.46)), (cx, y + int(sz * 0.72)), t + 1)
        elif kind == "sun":
            r = int(sz * 0.16)
            pygame.draw.circle(s, col, (cx, cy), r, t)
            for a_deg in (0, 45, 90, 135, 180, 225, 270, 315):
                a = math.radians(a_deg)
                pygame.draw.line(s, col,
                                 (cx + int((r + 3) * math.cos(a)), cy + int((r + 3) * math.sin(a))),
                                 (cx + int((r + int(sz * 0.09)) * math.cos(a)),
                                  cy + int((r + int(sz * 0.09)) * math.sin(a))), t)
        elif kind == "sound":
            pygame.draw.polygon(s, col, [(x + int(sz * 0.22), y + int(sz * 0.40)),
                                         (x + int(sz * 0.38), y + int(sz * 0.40)),
                                         (x + int(sz * 0.54), y + int(sz * 0.26)),
                                         (x + int(sz * 0.54), y + int(sz * 0.74)),
                                         (x + int(sz * 0.38), y + int(sz * 0.60)),
                                         (x + int(sz * 0.22), y + int(sz * 0.60))])
            pygame.draw.arc(s, col, (x + int(sz * 0.52), y + int(sz * 0.32),
                                     int(sz * 0.30), int(sz * 0.36)),
                            math.radians(-55), math.radians(55), t)
        elif kind == "battery":
            bw, bh = int(sz * 0.48), int(sz * 0.26)
            pygame.draw.rect(s, col, (cx - bw // 2, cy - bh // 2, bw, bh), t,
                             border_radius=int(sz * 0.05))
            pygame.draw.rect(s, col, (cx - bw // 2 + 2, cy - bh // 2 + 2, bw - 4, bh - 4))
            pygame.draw.rect(s, col, (cx + bw // 2 + 1, cy - int(sz * 0.06),
                                      int(sz * 0.06), int(sz * 0.12)))
        elif kind == "net":
            for rr in (0.30, 0.20, 0.10):
                rad = int(sz * rr)
                pygame.draw.arc(s, col, (cx - rad, cy - rad, 2 * rad, 2 * rad),
                                math.radians(-135), math.radians(-45), t)
            pygame.draw.circle(s, col, (cx, cy + int(sz * 0.12)), max(2, int(sz * 0.05)))
        elif kind == "sys":
            for i, yf in enumerate((0.32, 0.50, 0.68)):
                yy = y + int(sz * yf)
                pygame.draw.line(s, col, (x + int(sz * 0.24), yy),
                                 (x + int(sz * 0.76), yy), t)
                kx = x + int(sz * (0.62, 0.38, 0.55)[i])
                pygame.draw.circle(s, col, (kx, yy), max(2, int(sz * 0.07)), t)
        elif kind == "android":
            g = int(sz * 0.10)
            cell = int((sz - sz * 0.34 - g) / 2)
            x0 = x + int(sz * 0.17)
            y0 = y + int(sz * 0.17)
            for ix in range(2):
                for iy in range(2):
                    pygame.draw.rect(s, col, (x0 + ix * (cell + g), y0 + iy * (cell + g),
                                              cell, cell), t,
                                     border_radius=int(cell * 0.25))

    def app_settings(self, s):
        U = self.U
        W = self.W
        acc = COL_ACCENTS[self.accent_name]
        if self.settings_page is None:
            self.settings_hits = {}
            text(s, "Reglages", (int(32 * U), int(52 * U)), int(34 * U), COL_TEXT, True)
            # carte profil
            py = int(118 * U)
            glass_card(s, (int(20 * U), py, W - int(40 * U), int(116 * U)), int(26 * U), 40)
            av = pygame.Surface((int(72 * U), int(72 * U)), pygame.SRCALPHA)
            av.blit(gloss_icon(grad_round_icon(int(72 * U), (120, 130, 255), (200, 90, 200))), (0, 0))
            s.blit(av, (int(44 * U), py + int(22 * U)))
            text(s, "L", (int(44 * U) + int(36 * U), py + int(58 * U)), int(34 * U),
                 (255, 255, 255), True, anchor="center")
            text(s, "Luminara OS " + APP_VERSION, (int(140 * U), py + int(30 * U)),
                 int(21 * U), COL_TEXT, True)
            text(s, "Pixel 9 Pro (caiman)", (int(140 * U), py + int(62 * U)),
                 int(15 * U), COL_TEXT_DIM)
            cap, _st = Sys.battery()
            sections = [
                ("about", "A propos", "Version " + APP_VERSION, (110, 120, 150), "info"),
                ("display", "Affichage", f"Luminosite {int(self.cc_sliders[0].value)} %",
                 (70, 140, 240), "sun"),
                ("sound", "Son", f"Volume {self.volume} %", (245, 90, 140), "sound"),
                ("battery", "Batterie", f"{cap} %", (60, 200, 120), "battery"),
                ("network", "Reseau",
                 "Mode avion" if self.toggles["avion"] else
                 ("Wi-Fi active" if self.toggles["wifi"] else "Wi-Fi coupe"),
                 (60, 170, 230), "net"),
                ("android", "Android", self._android_short(), (40, 180, 150), "android"),
                ("system", "Systeme", "Redemarrer, eteindre", (150, 150, 170), "sys"),
            ]
            y = py + int(140 * U)
            gh = int(64 * U)
            glass_card(s, (int(20 * U), y, W - int(40 * U), gh * len(sections)),
                       int(24 * U), 34)
            for i, (key, name, sub, color, kind) in enumerate(sections):
                ry = y + i * gh
                self._chip(s, int(40 * U), ry + int(12 * U), int(40 * U), color, kind)
                text(s, name, (int(102 * U), ry + int(20 * U)), int(17 * U), COL_TEXT)
                text(s, sub, (W - int(96 * U), ry + int(20 * U)), int(14 * U),
                     COL_TEXT_DIM, anchor="topright")
                # chevron
                chx, chy = W - int(58 * U), ry + gh // 2
                pygame.draw.line(s, COL_TEXT_DIM, (chx, chy - int(7 * U)),
                                 (chx + int(8 * U), chy), max(2, int(3 * U)))
                pygame.draw.line(s, COL_TEXT_DIM, (chx + int(8 * U), chy),
                                 (chx, chy + int(7 * U)), max(2, int(3 * U)))
                if i > 0:
                    pygame.draw.line(s, (255, 255, 255, 26),
                                     (int(102 * U), ry), (W - int(24 * U), ry), 1)
                self.settings_hits[key] = pygame.Rect(int(20 * U), ry,
                                                      W - int(40 * U), gh)
        else:
            self.settings_detail(s, self.settings_page)

    def _android_short(self):
        if os.path.exists("/dev/binder"):
            return "Pret (binder present)"
        if os.path.isdir("/var/lib/waydroid"):
            return "Images installees"
        return "Non initialise"

    def settings_detail(self, s, page):
        U = self.U
        W = self.W
        acc = COL_ACCENTS[self.accent_name]
        self.settings_hits = {}
        # bouton retour
        r = pygame.Rect(int(20 * U), int(48 * U), int(90 * U), int(52 * U))
        glass_card(s, r, int(16 * U), 30)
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
                glass_card(s, (int(40 * U), y, W - int(80 * U), int(76 * U)), int(20 * U), 34)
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
                glass_card(s, (int(40 * U), y, W - int(80 * U), int(76 * U)), int(20 * U), 38)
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
        elif page == "android":
            text(s, "Android", (int(32 * U), y), int(28 * U), COL_TEXT, True)
            y += int(70 * U)
            binder_ok = os.path.exists("/dev/binder")
            imgs_ok = os.path.isdir("/var/lib/waydroid")
            rows = [("Binder du kernel", "present" if binder_ok else "absent"),
                    ("Waydroid", "installe" if os.path.exists("/usr/bin/waydroid") else "absent"),
                    ("Images Android", "installees" if imgs_ok else "a telecharger (~1 Go)")]
            for k, v in rows:
                text(s, k, (int(40 * U), y), int(15 * U), COL_TEXT_DIM)
                text(s, v, (W - int(40 * U), y), int(16 * U), COL_TEXT, True, anchor="topright")
                y += int(44 * U)
            y += int(16 * U)
            for name, act in (("1. Installer Android (images)", "init"),
                              ("2. Ouvrir Android", "start"),
                              ("3. Arreter Android", "stop")):
                glass_card(s, (int(40 * U), y, W - int(80 * U), int(76 * U)), int(20 * U), 38)
                text(s, name, (int(60 * U), y + int(26 * U)), int(18 * U), COL_TEXT, True)
                self.settings_hits["android:" + act] = pygame.Rect(
                    int(40 * U), y, W - int(80 * U), int(76 * U))
                y += int(92 * U)
            text(s, "Experimental : certaines apps (banques,", (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(30 * U)
            text(s, "Snapchat...) peuvent etre bloquees par", (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(30 * U)
            text(s, "Play Integrity.", (int(40 * U), y), int(14 * U), COL_TEXT_DIM)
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
                elif key.startswith("android:"):
                    a = key.split(":", 1)[1]
                    if a == "init":
                        try:
                            subprocess.Popen(["/usr/bin/luminara-android", "init"])
                        except Exception:
                            pass
                    elif a == "start":
                        self.request_android()
                    elif a == "stop":
                        try:
                            subprocess.Popen(["/usr/bin/luminara-android", "stop"])
                        except Exception:
                            pass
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
            self.kb["open"] = False
            return True
        acc = COL_ACCENTS[self.accent_name]
        row_h = int(64 * U)
        W = self.W
        rows = KB_ROWS_DIGITS if self.kb["digits"] else KB_ROWS
        for ri, row in enumerate(rows):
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
            self._kb_submit()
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
        rows = KB_ROWS_DIGITS if self.kb["digits"] else KB_ROWS
        for ri, row in enumerate(rows):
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

    def _kb_submit(self):
        """Valide le texte du clavier selon l'app qui l'a ouvert."""
        page = self.kb.get("page") or self.app
        txt = self.kb["buf"].strip()
        self.kb["buf"] = ""
        if not txt:
            return
        if page == "terminal":
            self._terminal_run(txt)
        elif page == "messages" and self.msgs["thread"] is not None:
            th = self.msgs["threads"][self.msgs["thread"]]
            th["msgs"].append(("me", txt))
            th["msgs"].append(("them", "Bien recu sur Luminara !"))
            th["time"] = "maint."
        elif page == "notes" and self.notes["view"] is not None:
            i = self.notes["view"]
            title, body = self.notes["items"][i]
            if not body:
                # premiere saisie = titre si encore generique
                if title in ("Nouvelle note", ""):
                    title = txt
                else:
                    body = txt
            else:
                body = body + "\n" + txt
            self.notes["items"][i] = (title, body)

    def _terminal_run(self, cmd):
        if not cmd.strip():
            return
        self.term["lines"].append("$ " + cmd)
        try:
            out = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True,
                                 text=True, timeout=8)
            res = (out.stdout + out.stderr).strip() or "(aucune sortie)"
            self.term["lines"].extend(res.split("\n")[-60:])
        except Exception as e:
            self.term["lines"].append("erreur: " + str(e))

    # ---------- app : telephone ----------
    def app_phone(self, s):
        U = self.U
        W = self.W
        text(s, "Telephone", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
        self.phone_hits = []
        ph = self.phone
        if ph["calling"]:
            name = ph["name"] or ph["num"]
            cx, cy, r = W // 2, int(380 * U), int(78 * U)
            pygame.draw.circle(s, COL_ACCENTS[self.accent_name], (cx, cy), r)
            glyph = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
            draw_glyph_phone(glyph, 2 * r)
            s.blit(glyph, (cx - r, cy - r))
            text(s, name, (cx, cy + r + int(36 * U)), int(32 * U), COL_TEXT, True,
                 anchor="midtop")
            el = int(time.time() - ph["start"])
            text(s, f"{el // 60:02d}:{el % 60:02d}", (cx, cy + r + int(86 * U)),
                 int(20 * U), COL_TEXT_DIM, anchor="midtop")
            text(s, "Appel en cours (demo : pas de modem)", (cx, cy + r + int(126 * U)),
                 int(14 * U), COL_TEXT_DIM, anchor="midtop")
            by = self.H - int(300 * U)
            btn = pygame.Surface((int(96 * U), int(96 * U)), pygame.SRCALPHA)
            pygame.draw.circle(btn, (230, 70, 70), (int(48 * U), int(48 * U)), int(48 * U))
            draw_glyph_phone(btn, int(96 * U))
            s.blit(btn, (cx - int(48 * U), by - int(48 * U)))
            self.phone_hits.append((pygame.Rect(cx - int(56 * U), by - int(56 * U),
                                                int(112 * U), int(112 * U)), "end", ""))
            return
        # affichage du numero
        disp = ph["num"] or "Composer un numero"
        col = COL_TEXT if ph["num"] else COL_TEXT_DIM
        text(s, disp, (W // 2, int(150 * U)), int(40 * U), col, True, anchor="midtop")
        if ph["num"]:
            bx = W - int(96 * U)
            r = pygame.Rect(bx, int(150 * U), int(64 * U), int(48 * U))
            glass_card(s, r, int(14 * U), 44)
            text(s, "<x", (r.centerx, r.centery), int(16 * U), COL_TEXT, True, anchor="center")
            self.phone_hits.append((r, "del", ""))
        # contacts rapides
        for i, (cname, cnum) in enumerate((("Alice", "0612345678"), ("Bureau", "0145678901"))):
            x = int(32 * U) + i * int(330 * U)
            r = pygame.Rect(x, int(248 * U), int(310 * U), int(60 * U))
            glass_card(s, r, int(18 * U), 40)
            text(s, cname, (x + int(24 * U), r.centery), int(17 * U), COL_TEXT, True,
                 anchor="midleft")
            self.phone_hits.append((r, "contact", (cname, cnum)))
        # pave numerique
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
        r0 = int(46 * U)
        for i, k in enumerate(keys):
            cx = int(W * (0.28 + 0.22 * (i % 3)))
            cy = int(430 * U) + (i // 3) * int(128 * U)
            circ = pygame.Surface((2 * r0, 2 * r0), pygame.SRCALPHA)
            pygame.draw.circle(circ, (255, 255, 255, 36), (r0, r0), r0)
            pygame.draw.circle(circ, (255, 255, 255, 70), (r0, r0), r0, 1)
            s.blit(circ, (cx - r0, cy - r0))
            text(s, k, (cx, cy), int(30 * U), COL_TEXT, True, anchor="center")
            self.phone_hits.append((pygame.Rect(cx - r0, cy - r0, 2 * r0, 2 * r0), "key", k))
        # bouton appel
        cy = int(1060 * U)
        btn = pygame.Surface((int(96 * U), int(96 * U)), pygame.SRCALPHA)
        pygame.draw.circle(btn, (50, 210, 110), (int(48 * U), int(48 * U)), int(48 * U))
        draw_glyph_phone(btn, int(96 * U))
        s.blit(btn, (W // 2 - int(48 * U), cy - int(48 * U)))
        self.phone_hits.append((pygame.Rect(W // 2 - int(56 * U), cy - int(56 * U),
                                            int(112 * U), int(112 * U)), "call", ""))

    def phone_tap(self, pos):
        ph = self.phone
        for r, act, arg in getattr(self, "phone_hits", []):
            if r.collidepoint(pos):
                if act == "key":
                    if len(ph["num"]) < 16:
                        ph["num"] += arg
                elif act == "del":
                    ph["num"] = ph["num"][:-1]
                elif act == "contact":
                    ph["name"], ph["num"] = arg
                    ph["calling"] = True
                    ph["start"] = time.time()
                elif act == "call":
                    if ph["num"]:
                        ph["name"] = ph["num"]
                        ph["calling"] = True
                        ph["start"] = time.time()
                elif act == "end":
                    ph["calling"] = False
                    ph["num"] = ""
                    ph["name"] = ""
                return

    # ---------- app : messages ----------
    def _wrap(self, txt, n):
        lines = []
        cur = ""
        for w in txt.split():
            if cur and len(cur) + 1 + len(w) > n:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w) if cur else w
        if cur:
            lines.append(cur)
        return lines or [""]

    def app_messages(self, s):
        U = self.U
        W = self.W
        acc = COL_ACCENTS[self.accent_name]
        self.msg_hits = []
        ti = self.msgs["thread"]
        if ti is None:
            text(s, "Messages", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
            y = int(130 * U)
            for i, th in enumerate(self.msgs["threads"]):
                glass_card(s, (int(24 * U), y, W - int(48 * U), int(104 * U)), int(22 * U), 38)
                pygame.draw.circle(s, acc, (int(70 * U), y + int(52 * U)), int(26 * U))
                text(s, th["name"][:1], (int(70 * U), y + int(52 * U)), int(22 * U),
                     (255, 255, 255), True, anchor="center")
                text(s, th["name"], (int(116 * U), y + int(20 * U)), int(19 * U), COL_TEXT, True)
                last = th["msgs"][-1][1] if th["msgs"] else ""
                text(s, last[:38], (int(116 * U), y + int(56 * U)), int(14 * U), COL_TEXT_DIM)
                text(s, th["time"], (W - int(44 * U), y + int(22 * U)), int(13 * U),
                     COL_TEXT_DIM, anchor="topright")
                self.msg_hits.append((pygame.Rect(int(24 * U), y, W - int(48 * U),
                                                  int(104 * U)), "thread", i))
                y += int(120 * U)
            return
        th = self.msgs["threads"][ti]
        r = pygame.Rect(int(24 * U), int(52 * U), int(84 * U), int(52 * U))
        glass_card(s, r, int(16 * U), 44)
        text(s, "< Retour", (r.centerx, r.centery), int(15 * U), COL_TEXT, True, anchor="center")
        self.msg_hits.append((r, "back", None))
        text(s, th["name"], (W // 2, int(66 * U)), int(22 * U), COL_TEXT, True, anchor="center")
        kb_y = self.H - int(300 * U)
        bottom = kb_y - int(20 * U) if self.kb["open"] else self.H - int(140 * U)
        y = int(140 * U)
        for who, txt in th["msgs"]:
            lines = self._wrap(txt, 30)
            bw = int(440 * U)
            bh = int(18 * U) + len(lines) * int(26 * U)
            if y + bh > bottom:
                break
            if who == "me":
                x = W - int(24 * U) - bw
                bub = pygame.Surface((bw, bh), pygame.SRCALPHA)
                pygame.draw.rect(bub, (*acc, 235), (0, 0, bw, bh), border_radius=int(20 * U))
                s.blit(bub, (x, y))
            else:
                x = int(24 * U)
                glass_card(s, (x, y, bw, bh), int(20 * U), 52)
            for li, ln in enumerate(lines):
                text(s, ln, (x + int(20 * U), y + int(12 * U) + li * int(26 * U)),
                     int(16 * U), COL_TEXT)
            y += bh + int(14 * U)
        # barre de saisie
        iy = bottom - int(64 * U) + int(20 * U)
        r = pygame.Rect(int(24 * U), iy, W - int(48 * U), int(64 * U))
        glass_card(s, r, int(20 * U), 50)
        txt = self.kb["buf"] if self.kb["open"] else ""
        text(s, txt or "Message...", (int(48 * U), r.centery), int(17 * U),
             COL_TEXT if txt else COL_TEXT_DIM, anchor="midleft")
        self.msg_hits.append((r, "input", None))

    def messages_tap(self, pos):
        for r, act, arg in getattr(self, "msg_hits", []):
            if r.collidepoint(pos):
                if act == "thread":
                    self.msgs["thread"] = arg
                elif act == "back":
                    self.msgs["thread"] = None
                    self.kb["open"] = False
                elif act == "input":
                    self.kb.update({"open": True, "page": "messages"})
                return

    # ---------- app : photos ----------
    def app_photos(self, s):
        U = self.U
        W = self.W
        self.photo_hits = []
        vi = self.photos["view"]
        if vi is None:
            text(s, "Photos", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
            gap = int(12 * U)
            tw = (W - int(48 * U) - 2 * gap) // 3
            for i, (title, c0, c1, kind) in enumerate(self.photos["items"]):
                x = int(24 * U) + (i % 3) * (tw + gap)
                y = int(130 * U) + (i // 3) * (tw + int(44 * U))
                th = pygame.transform.smoothscale(self.photo_thumbs[i], (tw, tw))
                s.blit(th, (x, y))
                text(s, title[:16], (x + tw // 2, y + tw + int(6 * U)), int(12 * U),
                     COL_TEXT_DIM, anchor="midtop")
                self.photo_hits.append((pygame.Rect(x, y, tw, tw), "open", i))
            return
        title = self.photos["items"][vi][0]
        r = pygame.Rect(int(24 * U), int(52 * U), int(84 * U), int(52 * U))
        glass_card(s, r, int(16 * U), 44)
        text(s, "< Retour", (r.centerx, r.centery), int(15 * U), COL_TEXT, True, anchor="center")
        self.photo_hits.append((r, "back", None))
        bw, bh = W - int(48 * U), int(980 * U)
        big = pygame.transform.smoothscale(self.photo_thumbs[vi], (bw, bh))
        s.blit(big, (int(24 * U), int(140 * U)))
        text(s, title, (W // 2, int(140 * U) + bh + int(24 * U)), int(22 * U),
             COL_TEXT, True, anchor="midtop")
        text(s, f"{vi + 1} / {len(self.photos['items'])}",
             (W // 2, int(140 * U) + bh + int(64 * U)), int(15 * U),
             COL_TEXT_DIM, anchor="midtop")
        self.photo_hits.append((pygame.Rect(int(24 * U), int(140 * U),
                                            bw // 3, bh), "prev", None))
        self.photo_hits.append((pygame.Rect(int(24 * U) + 2 * bw // 3, int(140 * U),
                                            bw // 3, bh), "next", None))

    def photos_tap(self, pos):
        for r, act, arg in getattr(self, "photo_hits", []):
            if r.collidepoint(pos):
                if act == "open":
                    self.photos["view"] = arg
                elif act == "back":
                    self.photos["view"] = None
                elif act == "prev":
                    self.photos["view"] = max(0, self.photos["view"] - 1)
                elif act == "next":
                    self.photos["view"] = min(len(self.photos["items"]) - 1,
                                               self.photos["view"] + 1)
                return

    # ---------- app : notes ----------
    def app_notes(self, s):
        U = self.U
        W = self.W
        self.notes_hits = []
        vi = self.notes["view"]
        if vi is None:
            text(s, "Notes", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
            r = pygame.Rect(W - int(220 * U), int(52 * U), int(188 * U), int(52 * U))
            glass_card(s, r, int(16 * U), 48)
            text(s, "+ Nouvelle", (r.centerx, r.centery), int(15 * U), COL_TEXT, True,
                 anchor="center")
            self.notes_hits.append((r, "new", None))
            y = int(140 * U)
            for i, (title, body) in enumerate(self.notes["items"]):
                glass_card(s, (int(24 * U), y, W - int(48 * U), int(104 * U)), int(22 * U), 38)
                text(s, title[:30], (int(48 * U), y + int(20 * U)), int(18 * U), COL_TEXT, True)
                prev = body.replace("\n", " ")[:46]
                text(s, prev, (int(48 * U), y + int(56 * U)), int(14 * U), COL_TEXT_DIM)
                self.notes_hits.append((pygame.Rect(int(24 * U), y, W - int(48 * U),
                                                    int(104 * U)), "open", i))
                y += int(120 * U)
            return
        title, body = self.notes["items"][vi]
        r = pygame.Rect(int(24 * U), int(52 * U), int(84 * U), int(52 * U))
        glass_card(s, r, int(16 * U), 44)
        text(s, "< Retour", (r.centerx, r.centery), int(15 * U), COL_TEXT, True, anchor="center")
        self.notes_hits.append((r, "back", None))
        text(s, title[:26], (W // 2, int(66 * U)), int(20 * U), COL_TEXT, True, anchor="center")
        y = int(150 * U)
        for ln in self._wrap(body.replace("\n", " "), 44)[:14]:
            text(s, ln, (int(36 * U), y), int(17 * U), COL_TEXT)
            y += int(30 * U)
        if self.kb["open"]:
            text(s, "> " + self.kb["buf"], (int(36 * U), self.H - int(350 * U)),
                 int(17 * U), COL_ACCENTS[self.accent_name], True)
        zone = pygame.Rect(int(36 * U), int(140 * U), W - int(72 * U), int(500 * U))
        self.notes_hits.append((zone, "edit", None))

    def notes_tap(self, pos):
        for r, act, arg in getattr(self, "notes_hits", []):
            if r.collidepoint(pos):
                if act == "open":
                    self.notes["view"] = arg
                elif act == "back":
                    self.notes["view"] = None
                    self.kb["open"] = False
                elif act == "new":
                    self.notes["items"].append(("Nouvelle note", ""))
                    self.notes["view"] = len(self.notes["items"]) - 1
                    self.kb.update({"open": True, "page": "notes", "buf": ""})
                elif act == "edit":
                    self.kb.update({"open": True, "page": "notes", "buf": ""})
                return

    # ---------- app : meteo ----------
    def app_weather(self, s):
        U = self.U
        W = self.W
        w = self.weather
        text(s, "Meteo", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
        y = int(130 * U)
        glass_card(s, (int(24 * U), y, W - int(48 * U), int(310 * U)), int(28 * U), 42)
        text(s, w["ville"], (int(52 * U), y + int(28 * U)), int(20 * U), COL_TEXT, True)
        text(s, f"{w['temp']}*", (int(52 * U), y + int(64 * U)), int(104 * U), COL_TEXT, True)
        text(s, w["desc"], (int(52 * U), y + int(200 * U)), int(20 * U), COL_TEXT)
        text(s, f"H {w['maxi']}*  L {w['mini']}*", (int(52 * U), y + int(240 * U)),
             int(17 * U), COL_TEXT_DIM)
        # soleil stylise en haut a droite
        cx, cy = W - int(140 * U), y + int(110 * U)
        pygame.draw.circle(s, (255, 214, 110), (cx, cy), int(38 * U))
        for a_deg in range(0, 360, 45):
            a = math.radians(a_deg)
            pygame.draw.line(s, (255, 214, 110),
                             (cx + int(50 * U * math.cos(a)), cy + int(50 * U * math.sin(a))),
                             (cx + int(64 * U * math.cos(a)), cy + int(64 * U * math.sin(a))),
                             max(2, int(4 * U)))
        y += int(350 * U)
        text(s, "Aujourd'hui", (int(36 * U), y), int(20 * U), COL_TEXT, True)
        y += int(50 * U)
        hours = [("13h", 13), ("15h", 14), ("17h", 13), ("19h", 10), ("21h", 8), ("23h", 7)]
        cw = (W - int(48 * U) - 5 * int(12 * U)) // 6
        for i, (h, tt) in enumerate(hours):
            x = int(24 * U) + i * (cw + int(12 * U))
            glass_card(s, (x, y, cw, int(120 * U)), int(18 * U), 40)
            text(s, h, (x + cw // 2, y + int(14 * U)), int(14 * U), COL_TEXT_DIM,
                 anchor="midtop")
            text(s, f"{tt}*", (x + cw // 2, y + int(48 * U)), int(22 * U), COL_TEXT, True,
                 anchor="midtop")
        y += int(170 * U)
        text(s, "Prochains jours", (int(36 * U), y), int(20 * U), COL_TEXT, True)
        y += int(50 * U)
        days = [("Demain", 8, 16, "Ensoleille"), ("Apres-demain", 9, 15, "Nuageux"),
                ("Samedi", 6, 13, "Pluie"), ("Dimanche", 7, 17, "Ensoleille"),
                ("Lundi", 10, 19, "Variable")]
        for name, mn, mx, desc in days:
            glass_card(s, (int(24 * U), y, W - int(48 * U), int(76 * U)), int(18 * U), 34)
            text(s, name, (int(48 * U), y + int(26 * U)), int(17 * U), COL_TEXT, True)
            text(s, desc, (int(240 * U), y + int(28 * U)), int(14 * U), COL_TEXT_DIM)
            text(s, f"{mn}* - {mx}*", (W - int(48 * U), y + int(26 * U)), int(17 * U),
                 COL_TEXT, True, anchor="topright")
            y += int(92 * U)
        text(s, "Donnees hors ligne (demonstration)", (int(36 * U), y + int(10 * U)),
             int(13 * U), COL_TEXT_DIM)

    # ---------- app : android (Waydroid) ----------
    def _android_state(self):
        return [
            ("Binder (kernel)", "present" if os.path.exists("/dev/binder") else "absent"),
            ("Waydroid", "installe" if os.path.exists("/usr/bin/waydroid") else "absent"),
            ("Images Android",
             "installees" if os.path.isdir("/var/lib/waydroid") else "a telecharger"),
        ]

    def app_android(self, s):
        U = self.U
        W = self.W
        text(s, "Android", (int(32 * U), int(56 * U)), int(30 * U), COL_TEXT, True)
        y = int(130 * U)
        glass_card(s, (int(24 * U), y, W - int(48 * U), int(200 * U)), int(24 * U), 38)
        yy = y + int(26 * U)
        for k, v in self._android_state():
            text(s, k, (int(48 * U), yy), int(16 * U), COL_TEXT_DIM)
            col = (90, 230, 140) if v in ("present", "installe", "installees") else (255, 190, 80)
            text(s, v.capitalize(), (W - int(48 * U), yy), int(17 * U), col, True,
                 anchor="topright")
            yy += int(52 * U)
        y += int(240 * U)
        self.android_hits = []
        for name, act in (("1. Installer Android (images)", "init"),
                          ("2. Ouvrir Android", "start"),
                          ("3. Arreter Android", "stop")):
            glass_card(s, (int(24 * U), y, W - int(48 * U), int(88 * U)), int(20 * U), 46)
            text(s, name, (int(52 * U), y + int(30 * U)), int(19 * U), COL_TEXT, True)
            self.android_hits.append((pygame.Rect(int(24 * U), y, W - int(48 * U),
                                                  int(88 * U)), act))
            y += int(104 * U)
        y += int(10 * U)
        for ln in ("Etape 1 : telecharge les images Android (~1 Go,",
                   "reseau requis). Etape 2 : ouvre la session,",
                   "installe tes APK, puis reviens a Luminara",
                   "en fermant la fenetre Android.",
                   "",
                   "Limite connue : Play Integrity peut bloquer",
                   "les apps bancaires et Snapchat meme si",
                   "Android demarre correctement."):
            text(s, ln, (int(36 * U), y), int(14 * U), COL_TEXT_DIM)
            y += int(30 * U)

    def android_tap(self, pos):
        for r, act in getattr(self, "android_hits", []):
            if r.collidepoint(pos):
                if act == "start":
                    self.request_android()
                else:
                    try:
                        subprocess.Popen(["/usr/bin/luminara-android", act])
                    except Exception:
                        pass
                return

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
            pygame.draw.ellipse(tile, (255, 255, 255, 44),
                                (-int(r * 0.5), -int(r * 0.85), int(r * 1.5), int(r * 1.3)))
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
            glass_card(s, r, int(18 * U), 44)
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
        glass_card(s, (int(40 * U), y, self.W - int(80 * U), int(84 * U)), int(22 * U), 42)
        text(s, "Aucune notification", (int(64 * U), y + int(32 * U)), int(17 * U),
             COL_TEXT_DIM)
        y += int(110 * U)
        glass_card(s, (int(40 * U), y, self.W - int(80 * U), int(84 * U)), int(22 * U), 42)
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
    elif name in ("phone", "messages", "messages-thread", "photos", "notes",
                  "weather", "android", "settings-android"):
        ui.screen = "home"
        if name == "settings-android":
            ui.open_app("settings")
            ui.settings_page = "android"
        elif name == "messages-thread":
            ui.open_app("messages")
            ui.msgs["thread"] = 0
        else:
            ui.open_app(name)
        ui.app_p = 1.0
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
