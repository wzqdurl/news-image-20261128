#!/usr/bin/env python3
"""The World in One Day -- Saturday 28 November 2026.

Draws a dense newspaper front page summarising the day's world news.
Python 3.13, standard library only, no network, fully deterministic:
two runs write byte-identical PNGs.

Layout (1024 x 1024):
  masthead, numbers strip, 13 main panels (3+3+3+4), world map with
  13 pins, ALSO band (23 one-liners, 2 columns), DATE CHECK box
  (12 wrong-date items, 2 columns), sources line.
"""

import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---- palette (newsprint) -----------------------------------------------
PAPER = (247, 242, 231)
INK = (26, 26, 26)
PANEL = (255, 253, 246)
RED = (179, 38, 30)
BLUE = (31, 78, 121)
TEAL = (23, 102, 102)
MUTED = (107, 98, 87)
RULE = (26, 26, 26)
LAND = (196, 196, 158)
LAND2 = (178, 190, 150)
SEA = (214, 228, 232)
GOLD = (176, 124, 24)
GREEN = (46, 110, 58)


class Canvas:
    """A plain RGB canvas backed by a bytearray."""

    def __init__(self, w, h, fill=PAPER):
        self.w, self.h = w, h
        self.px = bytearray(fill) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = c

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while True:
            self.rect(x - t // 2, y - t // 2, t, t, c)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill and d <= r * r:
                    self.set(xx, yy, c)
                elif not fill and r * r - 2 * r <= d <= r * r:
                    self.set(xx, yy, c)

    def poly(self, pts, c):
        """Scanline-fill a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa, xb = int(xs[j]), int(xs[j + 1])
                for x in range(max(0, xa), min(self.w, xb + 1)):
                    self.set(x, y, c)

    def blit(self, src, dx, dy):
        """Copy a sub-canvas in; nothing can escape the destination."""
        for y in range(src.h):
            ty = dy + y
            if not (0 <= ty < self.h):
                continue
            for x in range(src.w):
                tx = dx + x
                if not (0 <= tx < self.w):
                    continue
                i = (y * src.w + x) * 3
                j = (ty * self.w + tx) * 3
                self.px[j], self.px[j + 1], self.px[j + 2] = (
                    src.px[i], src.px[i + 1], src.px[i + 2])


def write_png(cv, path):
    """Encode the canvas as a deterministic PNG (filter 0, zlib 9)."""
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return png


# ---- hand-written 5x7 bitmap font --------------------------------------
# Each glyph is 7 rows of 5 bits. Lowercase maps to uppercase.
# '#' = ink, '.' = empty.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
}
FONT.update({
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "\u2013": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "\u2014": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "*": ("00000", "00100", "10101", "01110", "10101", "00100", "00000"),
    "\u00b7": ("00000", "00000", "00000", "01100", "01100", "00000", "00000"),
    "~": ("00000", "00000", "01001", "10110", "00000", "00000", "00000"),
    ">": ("10000", "01000", "00100", "00010", "00100", "01000", "10000"),
    "<": ("00001", "00010", "00100", "01000", "00100", "00010", "00001"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    "@": ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "^": ("00100", "01010", "10001", "00000", "00000", "00000", "00000"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    "\\": ("10000", "01000", "01000", "00100", "00010", "00010", "00001"),
})


def glyph(ch):
    """Uppercase-folded glyph lookup; raises on a missing glyph."""
    g = FONT.get(ch.upper())
    if g is None:
        raise ValueError("no glyph for %r" % ch)
    return g


def text_w(s, scale):
    """Pixel width of a string at a scale (6 units per char advance)."""
    return len(s) * 6 * scale


def draw_text(cv, x, y, text, color=INK, scale=1, align="left"):
    """Draw text; returns the (x, y, w, h) box it occupied."""
    bx = x
    if align == "center":
        bx = x - text_w(text, scale) // 2
    elif align == "right":
        bx = x - text_w(text, scale)
    xx = bx
    for ch in text:
        g = glyph(ch)
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == "1":
                    cv.rect(xx + c * scale, y + r * scale, scale, scale, color)
        xx += 6 * scale
    return (bx, y, text_w(text, scale), 7 * scale)


def wrap_text(s, max_w, scale):
    """Greedy word wrap; asserts every line fits the box."""
    max_chars = max(1, max_w // (6 * scale))
    lines, cur = [], ""
    for word in s.split(" "):
        trial = word if not cur else cur + " " + word
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    for ln in lines:
        if text_w(ln, scale) > max_w:
            raise ValueError("line too wide: %r" % ln)
    return lines

# ---- the day's news (from NEWS.md; nothing invented) --------------------
# Each panel: (kicker, headline line 1, headline line 2, sub line 1, sub line 2)
PANELS = [
    ("AFGHANISTAN", "SCHOOL BLAST KILLS 7,", "HURTS 99 IN KUNAR",
     "Blast at explosives depot beside a school;",
     "officials blame negligence."),
    ("UKRAINE WAR", "RECORD DRONE NIGHT", "OVER MOSCOW, KYIV",
     "Russia claims 1,246 drones downed, 123 near Moscow;",
     "Ukraine says 162 launched."),
    ("SAUDI ARABIA", "CRUISE MISSILE AT", "RIYADH SHOT DOWN",
     "Saudi defences down 4 missiles in all;",
     "Houthi media report strikes on Yemen."),
    ("TAIWAN", "KMT KEEPS TAIPEI;", "NUCLEAR VOTE PASSES",
     "Chiang Wan-an re-elected with 53.7%; KMT 11 areas,",
     "DPP 10; China sends 33 jets."),
    ("AUSTRALIA", "CONSERVATIVES SWEEP", "LABOR OUT IN VICTORIA",
     "Coalition ends 12 years of Labor rule;",
     "Jess Wilson, 36, to be first Liberal woman premier."),
    ("ISRAEL", "NETANYAHU OFFERS", "ROTATION, EISENKOT FIRST",
     "Caretaker PM proposes unity government; Eisenkot to",
     "serve first; talks Sunday 10am."),
    ("IRAN", "RIAL FALLS NEAR", "3 MILLION TO THE $",
     "Currency hits record low near 3m rials",
     "to the dollar amid sanctions and embargo."),
    ("FALKLANDS", "COURT LETS SEA LION", "OIL GO AHEAD",
     "Tribunal rules 18-3 against Argentina's bid to halt",
     "Sea Lion; drilling from Mar 2027."),
    ("GULF OF ADEN", "SHIP SEIZED OFF YEMEN,", "CREW SAFE IN HIDING",
     "Six Somali pirates briefly hijack MV Marsa Virgo;",
     "19 crew safe in safe room."),
    ("ALBANIA", "TIRANA PROTEST", "TURNS VIOLENT",
     "Thousands march on independence day;",
     "ministry set alight; tear gas fired."),
    ("BRITAIN", "UK BENEFITS OUTAGE", "WAS A CYBERATTACK",
     "DWP confirms deliberate cyberattack;",
     "services offline; payments continue."),
    ("SPAIN", "SPAIN VOTES SUNDAY", "RIGHT LEADS POLLS",
     "PP ~31.5%, PSOE ~29%, Vox ~18%;",
     "PP and Vox projected at ~190 of 350."),
    ("MARKETS", "BEST WEEK IN YEAR", "ON WALL STREET",
     "S&P 7,297 +1.6%, Dow 50,775 +1.2%,",
     "Nasdaq 24,130 +2.3%; Brent $95.44."),
]

ALSO = [
    "Iraq keeps fortifying Hawizeh Marshes on its Iran border.",
    "Saudi civil defence issues, then lifts, second Jizan alert.",
    "Malaysia PM Anwar postpones Dhaka visit (7-8 Dec).",
    "OPEC+ meets Sunday; traders weigh output rise.",
    "US Thanksgiving storm: 600,000 still without power.",
    "DMK backs revised delimitation Bill; Stalin hails win.",
    "INDIA bloc to oppose Delimitation Bill in Parliament.",
    "27 Bangladeshi nationals held in Gurugram sent back.",
    "Fashion brands shift ~10% of orders from Bangladesh.",
    "Bitcoin falls to about $59,800; ETF outflows $5.39bn.",
    "Silver jumps ~8% to $43.23; gold $3,668.50.",
    "REPORTED: Iran navy chief says Hormuz breakthrough on.",
    "UN peacekeepers prepare to leave southern Lebanon.",
    "Karthigai lamp lit at Thiruparankundram Hill.",
    "Hockey India elections cleared for 5 December.",
    "Tata Sons files caveats in Bombay, Supreme courts.",
    "Cricket: India crumble to 116 for 6 vs New Zealand.",
    "Duterte's ICC trial opens Monday in The Hague.",
    "REPORTED: Ukraine says laser downed Russian drone.",
    "Russia says it hit cargo ship in Black Sea off Odesa.",
    "Russia says it hit substation in Bila Tserkva.",
    "Houthi media report Saudi strikes on Yemen.",
    "Rahul Gandhi calls 850-seat plan 'BJP escape plan'.",
]

DATECHECK = [
    "US disables Pacific Archer, Gulf of Oman \u2014 27 Nov",
    "United Fidelity Bank shut; biggest US failure since Apr 2024 \u2014 27 Nov",
    "Bundestag passes EUR 556bn 2027 budget, 317-260 \u2014 27 Nov",
    "Kenya: Mackenzie guilty of manslaughter of 123 \u2014 27 Nov",
    "Peru helicopter crash kills 8; wreck found Fri \u2014 26-27 Nov",
    "Gaza: MSF says strike late Fri kills 2 staff \u2014 27 Nov",
    "Ukraine proposes Black Sea grain ceasefire \u2014 27 Nov",
    "Trump calls GDP figures 'fake', demands probe \u2014 27 Nov",
    "Two American jets clip wings taxiing at Reagan \u2014 27 Nov",
    "Canada top court upholds Quebec Bill 21 \u2014 27 Nov",
    "Hamas accuses Israel of targeting al-Hayya's son \u2014 27 Nov",
    "Argentina bans central bank printing money for govt \u2014 26 Nov",
]

NUMBERS = [
    "BRENT $95.44 -1.2%  \u00b7  WTI $83.08  \u00b7  GOLD $3,668.50 +3.8%  \u00b7  S&P 7,297 +1.6%",
    "DOW 50,775 +1.2%  \u00b7  NASDAQ 24,130 +2.3%  \u00b7  1,246 DRONES CLAIMED DOWNED  \u00b7  KUNAR 7 KILLED, 99 HURT",
]

SOURCES = ("SOURCES: REUTERS \u00b7 AP \u00b7 AFP \u00b7 AL JAZEERA \u00b7 CNN \u00b7 DAWN \u00b7 KYIV POST "
           "\u00b7 STRAITS TIMES \u00b7 WION \u00b7 THE HINDU \u00b7 ARAB NEWS \u00b7 NIKKEI ASIA "
           "\u2014 ALL STORIES VERIFIED 28 NOVEMBER 2026")

# Pins: (number, label, lat, lon, label dx, label dy, label side)
# Label offsets are tuned so no two label boxes collide (checked in code).
PINS = [
    (1, "KUNAR", 34.9, 71.1, 10, -26, "l"),
    (2, "KYIV", 50.45, 30.52, -50, -34, "l"),
    (3, "RIYADH", 24.7, 46.7, 12, 12, "l"),
    (4, "TAIPEI", 25.03, 121.56, -58, -24, "l"),
    (5, "MELBOURNE", -37.8, 144.96, -84, 10, "l"),
    (6, "JERUSALEM", 31.77, 35.21, -80, 14, "l"),
    (7, "TEHRAN", 35.7, 51.4, 12, -28, "l"),
    (8, "FALKLANDS", -51.7, -57.85, 12, -8, "l"),
    (9, "GULF OF ADEN", 12.5, 45.0, 14, 14, "l"),
    (10, "TIRANA", 41.33, 19.82, 12, -30, "l"),
    (11, "LONDON", 51.5, -0.13, -70, -34, "l"),
    (12, "MADRID", 40.4, -3.7, -70, 16, "l"),
    (13, "NEW YORK", 40.7, -74.0, 12, -26, "l"),
]

# Rough continent outlines as (lon, lat) polygons, equirectangular.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73), (-60, 60),
     (-55, 47), (-70, 42), (-75, 35), (-80, 26), (-90, 21), (-97, 16),
     (-105, 20), (-110, 23), (-120, 34), (-125, 48), (-150, 60), (-168, 66)],
    [(-45, 60), (-30, 68), (-20, 70), (-30, 76), (-55, 76), (-60, 70), (-45, 60)],
    [(-80, 10), (-70, 12), (-60, 8), (-50, 0), (-35, -8), (-40, -20),
     (-48, -28), (-58, -35), (-65, -45), (-70, -54), (-73, -40), (-72, -20),
     (-80, -5), (-80, 10)],
    [(-10, 36), (-9, 43), (-2, 48), (0, 51), (5, 53), (8, 57), (10, 59),
     (18, 56), (21, 55), (24, 58), (28, 60), (30, 62), (30, 70), (25, 71),
     (18, 69), (12, 65), (5, 60), (5, 58), (-5, 50), (-10, 43), (-10, 36)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28),
     (43, 12), (51, 11), (48, 0), (40, -10), (35, -20), (32, -28),
     (26, -34), (20, -35), (15, -27), (12, -18), (9, -1), (9, 4),
     (-8, 5), (-13, 8), (-17, 15)],
    [(30, 36), (40, 38), (48, 40), (55, 45), (60, 50), (70, 55), (75, 60),
     (90, 68), (110, 72), (130, 72), (150, 70), (170, 67), (178, 65),
     (170, 60), (160, 55), (158, 50), (142, 45), (140, 40), (135, 35),
     (130, 33), (127, 35), (122, 38), (120, 32), (122, 28), (118, 25),
     (110, 20), (108, 15), (105, 10), (100, 8), (98, 12), (95, 16),
     (92, 21), (89, 22), (86, 20), (80, 15), (77, 8), (75, 12), (72, 20),
     (68, 23), (66, 25), (61, 25), (57, 26), (54, 26), (51, 28), (48, 30),
     (43, 29), (40, 31), (36, 36), (30, 36)],
    [(113, -22), (114, -30), (115, -35), (120, -34), (129, -32), (132, -32),
     (137, -35), (140, -38), (145, -38), (150, -37), (153, -32), (153, -27),
     (150, -22), (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20), (113, -22)],
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51), (-5, 50)],
    [(130, 31), (133, 34), (137, 35), (140, 38), (141, 42), (144, 44),
     (141, 39), (139, 36), (135, 33), (131, 32), (130, 31)],
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -25), (44, -25),
     (43, -20), (44, -16)],
    [(167, -45), (170, -42), (174, -38), (178, -37), (176, -40), (173, -42),
     (168, -46), (167, -45)],
]


# ---- scenes: each draws into its own sub-canvas, blitted into a panel --
def scene_canvas(w, h, sky):
    return Canvas(w, h, sky)


def s_blast(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 16, w, 16, (90, 90, 84))
    cv.rect(8, h - 30, 40, 14, (120, 110, 96))
    cv.rect(52, h - 26, 30, 10, (120, 110, 96))
    cv.rect(14, h - 38, 10, 8, (120, 110, 96))
    cx, cy = w // 2 + 30, 14
    for r, c in ((16, (255, 140, 40)), (11, (255, 190, 60)), (6, (255, 240, 160))):
        cv.circle(cx, cy, r, c)
    for dx, dy in ((-18, -4), (18, 6), (-10, 12), (14, -12), (0, 18)):
        cv.line(cx, cy, cx + dx, cy + dy, (255, 140, 40), 2)
    cv.rect(0, h - 3, w, 3, (60, 60, 56))


def s_drones(cv):
    w, h = cv.w, cv.h
    cv.circle(w - 24, 8, 5, (235, 235, 210))
    for i, (x, y) in enumerate(((20, 12), (60, 22), (110, 10), (160, 26),
                                (210, 14), (260, 24), (300, 12))):
        cv.line(x - 12, y + 4, x, y, (255, 120, 60), 1)
        cv.circle(x, y, 2, (255, 200, 90))
        cv.circle(x, y, 1, (255, 255, 255))
    cv.rect(0, h - 8, w, 8, (40, 44, 60))
    for x in range(10, w, 34):
        cv.rect(x, h - 16, 14, 8, (40, 44, 60))


def s_missile(cv):
    w, h = cv.w, cv.h
    for x in range(0, w, 26):
        cv.rect(x, h - 12, 16, 12, (150, 140, 120))
        cv.rect(x + 3, h - 20, 10, 8, (150, 140, 120))
    cv.line(10, h - 8, w // 2, 8, (200, 60, 40), 2)
    cv.line(w // 2, 8, w - 30, h - 16, (200, 60, 40), 1)
    cv.circle(w // 2, 8, 7, (255, 200, 60))
    cv.circle(w // 2, 8, 3, (255, 255, 255))
    for dx, dy in ((-9, -3), (9, -3), (-6, 7), (7, 6)):
        cv.line(w // 2, 8, w // 2 + dx, 8 + dy, (255, 140, 40), 1)


def s_ballot(cv):
    w, h = cv.w, cv.h
    cv.rect(w // 2 - 34, h - 22, 68, 22, (120, 70, 40))
    cv.rect(w // 2 - 38, h - 26, 76, 5, (90, 50, 28))
    cv.rect(w // 2 - 8, h - 34, 16, 9, (255, 253, 246))
    cv.rect(w // 2 - 26, 6, 14, 18, (255, 253, 246))
    cv.line(w // 2 - 24, 15, w // 2 - 20, 20, GREEN, 2)
    cv.line(w // 2 - 20, 20, w // 2 - 14, 9, GREEN, 2)
    for i, bh in enumerate((10, 16, 22)):
        x = w - 70 + i * 16
        cv.rect(x, h - 6 - bh, 10, bh, (31, 78, 121))


def s_parliament(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 6, w, 6, (90, 90, 84))
    cv.rect(w // 2 - 52, h - 26, 104, 20, (190, 180, 160))
    cv.circle(w // 2, h - 26, 16, (190, 180, 160))
    cv.rect(w // 2 - 2, h - 46, 4, 6, (150, 40, 30))
    for i in range(5):
        cv.rect(w // 2 - 44 + i * 18, h - 22, 8, 16, (247, 242, 231))


def s_handshake(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 6, w, 6, (90, 90, 84))
    # rotation / swap arrows: the rotating premiership
    cv.line(w // 2 - 30, 8, w // 2 + 30, 8, GOLD, 2)
    cv.line(w // 2 + 30, 8, w // 2 + 22, 4, GOLD, 2)
    cv.line(w // 2 + 30, 8, w // 2 + 22, 12, GOLD, 2)
    cv.line(w // 2 + 30, 18, w // 2 - 30, 18, GOLD, 2)
    cv.line(w // 2 - 30, 18, w // 2 - 22, 14, GOLD, 2)
    cv.line(w // 2 - 30, 18, w // 2 - 22, 22, GOLD, 2)
    # two figures meeting at a table
    cv.circle(26, h - 30, 5, (150, 40, 30))
    cv.rect(20, h - 24, 12, 12, (150, 40, 30))
    cv.circle(w - 26, h - 30, 5, (31, 78, 121))
    cv.rect(w - 32, h - 24, 12, 12, (31, 78, 121))
    cv.rect(w // 2 - 22, h - 16, 44, 4, (120, 70, 40))
    cv.rect(w // 2 - 2, h - 12, 4, 6, (120, 70, 40))


def s_chart_down(cv):
    w, h = cv.w, cv.h
    for i, bh in enumerate((26, 22, 16, 10)):
        x = 20 + i * 22
        cv.rect(x, h - 8 - bh, 12, bh, (31, 78, 121))
    cv.line(14, 8, w - 20, h - 10, RED, 3)
    cv.line(w - 20, h - 10, w - 30, h - 16, RED, 3)
    cv.line(w - 20, h - 10, w - 28, h - 6, RED, 3)
    cv.rect(w - 64, 4, 56, 12, RED)
    draw_text(cv, w - 61, 6, "RIAL", (255, 255, 255), 1)


def s_rig(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 12, w, 12, (31, 78, 121))
    for y in (h - 8, h - 4):
        for x in range(0, w, 18):
            cv.line(x, y, x + 9, y, (255, 255, 255), 1)
    cx = w // 2
    cv.rect(cx - 34, h - 26, 68, 14, (120, 70, 40))
    cv.rect(cx - 26, h - 36, 10, 10, (120, 70, 40))
    cv.rect(cx + 16, h - 36, 10, 10, (120, 70, 40))
    cv.line(cx - 26, h - 36, cx - 10, h - 52, (90, 50, 28), 2)
    cv.line(cx + 26, h - 36, cx + 10, h - 52, (90, 50, 28), 2)
    cv.line(cx - 10, h - 52, cx + 10, h - 52, (90, 50, 28), 2)
    cv.circle(cx, h - 56, 3, GOLD)
    cv.line(cx - 34, h - 26, cx - 44, h - 12, (90, 50, 28), 2)
    cv.line(cx + 34, h - 26, cx + 44, h - 12, (90, 50, 28), 2)


def s_ship(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 12, w, 12, (31, 78, 121))
    for y in (h - 8, h - 4):
        for x in range(0, w, 18):
            cv.line(x, y, x + 9, y, (255, 255, 255), 1)
    cx = w // 2 - 10
    cv.rect(cx - 40, h - 26, 96, 10, (120, 70, 40))
    cv.rect(cx - 28, h - 36, 40, 10, (150, 140, 120))
    cv.rect(cx + 8, h - 40, 4, 24, (90, 50, 28))
    cv.rect(cx + 12, h - 40, 12, 8, RED)
    cv.rect(cx + 52, h - 22, 22, 6, (60, 60, 56))
    cv.line(cx + 52, h - 22, cx + 60, h - 30, (60, 60, 56), 2)


def s_protest(cv):
    w, h = cv.w, cv.h
    cv.rect(0, h - 18, w, 18, (90, 90, 84))
    cv.rect(12, h - 34, 44, 16, (150, 140, 120))
    cv.rect(18, h - 40, 8, 6, (150, 140, 120))
    cv.circle(20, h - 44, 5, (255, 140, 40))
    cv.circle(24, h - 48, 3, (255, 200, 60))
    for i, x in enumerate(range(90, w - 10, 22)):
        cv.circle(x, h - 24, 4, (31, 78, 121) if i % 2 else (179, 38, 30))
        cv.rect(x - 4, h - 20, 8, 10, (31, 78, 121) if i % 2 else (179, 38, 30))
        cv.line(x, h - 30, x + (6 if i % 2 else -6), h - 38, INK, 1)


def s_cyber(cv):
    w, h = cv.w, cv.h
    cv.rect(w // 2 - 40, 4, 80, 26, (26, 26, 26))
    cv.rect(w // 2 - 36, 7, 72, 20, (120, 200, 220))
    cv.rect(w // 2 - 8, 30, 16, 4, (26, 26, 26))
    cv.rect(w // 2 - 18, 34, 36, 2, (26, 26, 26))
    cv.line(w // 2, 10, w // 2 - 8, 24, (179, 38, 30), 2)
    cv.line(w // 2, 10, w // 2 + 8, 24, (179, 38, 30), 2)
    cv.line(w // 2 - 8, 24, w // 2 + 8, 24, (179, 38, 30), 2)
    cv.line(w // 2, 14, w // 2, 19, (179, 38, 30), 2)
    cv.circle(w // 2, 22, 1, (179, 38, 30))
    for x in (12, w - 22):
        cv.rect(x, 8, 8, 22, (46, 110, 58))
        cv.circle(x + 4, 7, 4, GOLD)


def s_chart_up(cv):
    w, h = cv.w, cv.h
    for i, bh in enumerate((8, 14, 20, 28)):
        x = 20 + i * 22
        cv.rect(x, h - 8 - bh, 12, bh, GREEN)
    cv.line(14, h - 10, w - 20, 6, GREEN, 3)
    cv.line(w - 20, 6, w - 30, 6, GREEN, 3)
    cv.line(w - 20, 6, w - 20, 16, GREEN, 3)
    cv.rect(w - 64, 4, 56, 12, GREEN)
    draw_text(cv, w - 62, 6, "S&P +", (255, 255, 255), 1)


SCENES = [s_blast, s_drones, s_missile, s_ballot, s_parliament,
          s_handshake, s_chart_down, s_rig, s_ship, s_protest,
          s_cyber, s_ballot, s_chart_up]
SCENE_SKY = [(250, 230, 200), (24, 30, 48), (250, 230, 200), (232, 240, 232),
             (232, 240, 232), (232, 240, 232), (250, 240, 220), (214, 228, 232),
             (214, 228, 232), (250, 230, 200), (232, 240, 232), (232, 240, 232),
             (232, 240, 232)]

# ---- layout ------------------------------------------------------------
BOXES = []  # registered text boxes, for the overlap self-check


def register(box):
    BOXES.append(box)
    return box


def draw_panel(cv, x, y, w, h, idx):
    kicker, h1, h2, s1, s2 = PANELS[idx]
    cv.rect(x, y, w, h, PANEL)
    cv.rect(x, y, w, h, INK)  # border via outline below
    cv.rect(x + 1, y + 1, w - 2, h - 2, PANEL)
    scene_h = 38
    sc = scene_canvas(w - 2, scene_h, SCENE_SKY[idx])
    SCENES[idx](sc)
    cv.blit(sc, x + 1, y + 1)
    cv.hline(x, y + 1 + scene_h, w, INK)
    ty = y + 1 + scene_h + 4
    register(draw_text(cv, x + 8, ty, kicker, RED, 1))
    ty += 10
    register(draw_text(cv, x + 8, ty, h1, INK, 2))
    ty += 16
    register(draw_text(cv, x + 8, ty, h2, INK, 2))
    ty += 16
    register(draw_text(cv, x + 8, ty, s1, MUTED, 1))
    ty += 9
    register(draw_text(cv, x + 8, ty, s2, MUTED, 1))


def project(lon, lat, mx, my, mw, mh):
    return (mx + int((lon + 180.0) / 360.0 * mw),
            my + int((90.0 - lat) / 180.0 * mh))


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, SEA)
    cv.rect(x, y, w, h, INK)
    cv.rect(x + 1, y + 1, w - 2, h - 2, SEA)
    register(draw_text(cv, x + 8, y + 5, "THE WORLD \u2014 13 PINS, ONE DAY",
                       BLUE, 1))
    mx, my, mw, mh = x + 6, y + 18, w - 12, h - 24
    for poly in CONTINENTS:
        pts = [project(lon, lat, mx, my, mw, mh) for lon, lat in poly]
        cv.poly(pts, LAND)
    badges = []
    for num, label, lat, lon, dx, dy, _side in PINS:
        px, py = project(lon, lat, mx, my, mw, mh)
        cv.circle(px, py, 4, RED)
        cv.circle(px, py, 2, (255, 255, 255))
        lx, ly = px + dx, py + dy
        cv.line(px, py, lx + 8, ly + 4, RED, 1)
        tw = text_w(str(num) + " " + label, 1)
        bx, by = lx, ly
        cv.rect(bx - 2, by - 2, tw + 4, 11, (255, 253, 246))
        cv.rect(bx - 2, by - 2, tw + 4, 11, RED)
        cv.rect(bx - 1, by - 1, tw + 2, 9, (255, 253, 246))
        register(draw_text(cv, bx, by, str(num) + " " + label, RED, 1))
        badges.append((bx - 2, by - 2, tw + 4, 11))
    return badges


def boxes_overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def build():
    cv = Canvas(W, H, PAPER)
    # Masthead
    register(draw_text(cv, W // 2, 12, "THE WORLD IN ONE DAY", INK, 6,
                       align="center"))
    register(draw_text(cv, W // 2, 62, "SATURDAY 28 NOVEMBER 2026", RED, 2,
                       align="center"))
    cv.hline(14, 88, W - 28, INK, 2)
    cv.hline(14, 92, W - 28, INK, 1)
    # Numbers strip
    for i, line in enumerate(NUMBERS):
        register(draw_text(cv, W // 2, 98 + i * 13, line, INK, 1,
                           align="center"))
    cv.hline(14, 126, W - 28, INK, 1)
    # Panels: rows of 3, 3, 3, 4
    px, py, pw3, ph, gap = 14, 132, 326, 104, 8
    pw4 = (W - 2 * px - 3 * gap) // 4
    rows = [(3, pw3), (3, pw3), (3, pw3), (4, pw4)]
    idx = 0
    for r, (count, pw) in enumerate(rows):
        row_w = count * pw + (count - 1) * gap
        x0 = (W - row_w) // 2
        for c in range(count):
            draw_panel(cv, x0 + c * (pw + gap), py + r * (ph + gap),
                       pw, ph, idx)
            idx += 1
    # Map
    map_y = py + 4 * ph + 3 * gap + 6
    badges = draw_map(cv, 14, map_y, W - 28, 178)
    # ALSO band
    ay = map_y + 178 + 6
    register(draw_text(cv, 14, ay, "ALSO TODAY", INK, 2))
    cv.hline(14, ay + 16, W - 28, INK, 1)
    col_w = (W - 28 - 20) // 2
    for i, item in enumerate(ALSO):
        col = i // 12
        row = i % 12
        xx = 14 + col * (col_w + 20)
        yy = ay + 22 + row * 12
        register(draw_text(cv, xx, yy, "\u00b7 " + item, INK, 1))
    # DATE CHECK box
    dy = ay + 22 + 12 * 12 + 8
    cv.rect(14, dy, W - 28, 72, RED)
    cv.rect(15, dy + 1, W - 30, 70, PANEL)
    register(draw_text(cv, 22, dy + 5,
                       "DATE CHECK \u2014 NOT 28 NOVEMBER NEWS (LEFT OUT)",
                       RED, 1))
    for i, item in enumerate(DATECHECK):
        col = i // 6
        row = i % 6
        xx = 22 + col * ((W - 44 - 20) // 2 + 20)
        yy = dy + 17 + row * 9
        register(draw_text(cv, xx, yy, "X " + item, MUTED, 1))
    # Sources line
    register(draw_text(cv, 14, H - 14, SOURCES, MUTED, 1))
    return cv, badges


def check_png(path):
    """Re-parse the PNG and verify structure, CRCs, size and dimensions."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) > 1048576:
        raise ValueError("PNG over 1 MiB: %d" % len(data))
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature")
    pos, w, h, seen_idat = 8, None, None, False
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        if zlib.crc32(tag + body) & 0xFFFFFFFF != crc:
            raise ValueError("bad CRC in chunk %r" % tag)
        if tag == b"IHDR":
            w, h = struct.unpack(">II", body[:8])
        if tag == b"IDAT":
            seen_idat = True
        if tag == b"IEND":
            break
        pos += 12 + ln
    if (w, h) != (W, H):
        raise ValueError("bad dimensions %r" % ((w, h),))
    if not seen_idat:
        raise ValueError("no IDAT")
    return len(data)


def self_check(cv, badges):
    # Counts asserted.
    if len(PANELS) != 13:
        raise ValueError("panels != 13")
    if len(ALSO) != 23:
        raise ValueError("ALSO != 23")
    if len(PINS) != 13:
        raise ValueError("pins != 13")
    if len(DATECHECK) != 12:
        raise ValueError("DATE CHECK != 12")
    # Every rendered string uses only glyphs that exist.
    texts = ([p[0] for p in PANELS] + [p[1] for p in PANELS]
             + [p[2] for p in PANELS] + [p[3] for p in PANELS]
             + [p[4] for p in PANELS] + ALSO + DATECHECK + NUMBERS
             + ["THE WORLD IN ONE DAY", "SATURDAY 28 NOVEMBER 2026",
                "THE WORLD \u2014 13 PINS, ONE DAY", "ALSO TODAY",
                "DATE CHECK \u2014 NOT 28 NOVEMBER NEWS (LEFT OUT)", SOURCES,
                "RIAL", "S&P +"])
    for t in texts:
        for ch in t:
            glyph(ch)
    # Headlines and subs fit their own panel widths (326 for rows 1-3,
    # 243 for the 4-panel row).
    for idx, (kicker, h1, h2, s1, s2) in enumerate(PANELS):
        inner = (326 if idx < 9 else 243) - 16
        if text_w(kicker, 1) > inner:
            raise ValueError("kicker too wide: %r" % kicker)
        for hl in (h1, h2):
            if text_w(hl, 2) > inner:
                raise ValueError("headline too wide: %r" % hl)
        for sl in (s1, s2):
            if text_w(sl, 1) > inner:
                raise ValueError("sub too wide: %r" % sl)
    for item in ALSO:
        if text_w("\u00b7 " + item, 1) > (W - 28 - 20) // 2:
            raise ValueError("ALSO too wide: %r" % item)
    for item in DATECHECK:
        if text_w("X " + item, 1) > (W - 44 - 20) // 2:
            raise ValueError("DATE CHECK too wide: %r" % item)
    if text_w(SOURCES, 1) > W - 28:
        raise ValueError("sources line too wide")
    # No registered text box overlaps another (same-region text).
    for i in range(len(BOXES)):
        for j in range(i + 1, len(BOXES)):
            if boxes_overlap(BOXES[i], BOXES[j]):
                raise ValueError("text boxes overlap: %r vs %r"
                                 % (BOXES[i], BOXES[j]))
    # No two pin badges collide.
    for i in range(len(badges)):
        for j in range(i + 1, len(badges)):
            if boxes_overlap(badges[i], badges[j]):
                raise ValueError("pin badges collide: %r vs %r"
                                 % (badges[i], badges[j]))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output/entry.png")
    out_path = out_dir if out_dir.endswith(".png") else os.path.join(out_dir, "entry.png")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cv, badges = build()
    self_check(cv, badges)
    write_png(cv, out_path)
    check_png(out_path)
    print("wrote %s" % out_path)


if __name__ == "__main__":
    main()
