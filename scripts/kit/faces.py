"""Draw the shared face atlases (Roblox-style decal faces) with PIL.

Atlases are square grids of cells (GRID); a cell covers the whole face decal (u across +-60
degrees of the cylinder head, v over the head height). Index order matches acting.EYES / BROWS /
MOUTHS / EXTRAS / PUPILS. Eye whites are pure white so the shader can use the red channel as a
mask for the pupils. Brows are a layer of their own: an expression mixes eyes, brows, mouth, two
overlays and a pupil style and size (kit/acting.face_code).
"""

import math

from PIL import Image, ImageDraw, ImageFilter

from .acting import EYES, BROWS, MOUTHS, EXTRAS, PUPILS

CELL = 512
SS = 2
AX = 0.894  # u units per v unit so circles stay round on the cylinder
INK = (34, 24, 26, 255)
WHITE = (255, 255, 255, 255)
MOUTH_IN = (112, 30, 38, 255)
TONGUE = (226, 106, 112, 255)
TEETH = (255, 252, 246, 255)
TEAR = (132, 200, 255, 225)
EYE_CV = 0.565
EYE_DU = 0.128
MOUTH_CV = 0.355
PUPIL_CV = EYE_CV - 0.006


def _grid(n):
    return max(2, math.ceil(math.sqrt(n)))


GRID = {"eyes": _grid(len(EYES)), "brows": _grid(len(BROWS)), "mouths": _grid(len(MOUTHS)),
        "extras": _grid(len(EXTRAS)), "pupils": _grid(len(PUPILS))}


class Pen:
    def __init__(self):
        self.size = CELL * SS
        self.img = Image.new("RGBA", (self.size, self.size), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, u, v):
        return (u * self.size, (1 - v) * self.size)

    def poly(self, pts, fill=None, outline=None, width=0.0):
        xy = [self.p(u, v) for u, v in pts]
        if fill:
            self.d.polygon(xy, fill=fill)
        if outline and width:
            self.line(pts + [pts[0]], outline, width)

    def line(self, pts, color, width):
        w = max(1, int(width * self.size))
        xy = [self.p(u, v) for u, v in pts]
        self.d.line(xy, fill=color, width=w, joint="curve")
        r = w / 2
        for x, y in (xy[0], xy[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def taper(self, pts, color, w0, w1):
        """Stroke whose width tapers from w0 to w1 along the points."""
        n = len(pts)
        left, right = [], []
        for i, (u, v) in enumerate(pts):
            a = pts[max(0, i - 1)]
            b = pts[min(n - 1, i + 1)]
            du, dv = (b[0] - a[0]) / AX, b[1] - a[1]
            L = math.hypot(du, dv) or 1
            nu, nv = -dv / L * AX, du / L
            w = (w0 + (w1 - w0) * i / max(1, n - 1)) / 2
            left.append((u + nu * w, v + nv * w))
            right.append((u - nu * w, v - nv * w))
        self.poly(left + right[::-1], fill=color)
        for (u, v), w in ((pts[0], w0), (pts[-1], w1)):
            self.ellipse(u, v, w / 2, w / 2, color)

    def ellipse(self, u, v, ru, rv, fill, outline=None, width=0.0):
        x0, y0 = self.p(u - ru * AX, v + rv)
        x1, y1 = self.p(u + ru * AX, v - rv)
        self.d.ellipse([x0, y0, x1, y1], fill=fill)
        if outline and width:
            self.d.ellipse([x0, y0, x1, y1], outline=outline, width=max(1, int(width * self.size)))

    def done(self, blur=0):
        im = self.img
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        return im.resize((CELL, CELL), Image.LANCZOS)


def arc(cu, cv, hw, depth, n=24, sign=1):
    """Points of a parabola-like arc; sign=1 curves down in the middle (smile)."""
    return [(cu + hw * (2 * i / (n - 1) - 1), cv - sign * depth * (1 - (2 * i / (n - 1) - 1) ** 2)) for i in range(n)]


# ------------------------------------------------------------------ eyes
def eye_shape(pen, side, cu, cv, hw=0.052, hh=0.072, k_top=1.0, k_bot=1.0, tilt_out=0.0, tilt_in=0.0, wet=False, lash=0.016):
    """side: -1 for the eye on the viewer's left (character's right)."""
    n = 36
    top, bot = [], []
    for i in range(n):
        x = 2 * i / (n - 1) - 1
        outer = x * side  # +1 at the outer corner
        s = math.sqrt(max(0.0, 1 - x * x))
        t = cv + hh * s * k_top + tilt_out * hh * max(0.0, outer) * 1.0 + tilt_in * hh * max(0.0, -outer)
        b = cv - hh * s * k_bot
        if t < b:
            t = b = (t + b) / 2
        top.append((cu + hw * x, t))
        bot.append((cu + hw * x, b))
    shape = top + bot[::-1]
    pen.poly(shape, fill=WHITE)
    if wet:
        pen.poly([(u, v) for u, v in bot[4:-4]] + [(u, v + hh * 0.35) for u, v in bot[4:-4]][::-1], fill=(190, 225, 255, 255))
    pen.line(bot, INK, 0.010)
    pen.line(top, INK, lash)
    # outer lash flick
    end = top[-1] if side > 0 else top[0]
    pen.line([end, (end[0] + side * hw * 0.32, end[1] + hh * 0.18)], INK, lash * 0.8)


def brow(pen, side, cu, cv, inner=0.0, outer=0.0, arch=0.012, w0=0.024, w1=0.012, hw=0.06):
    pts = []
    n = 14
    for i in range(n):
        t = i / (n - 1)  # 0 inner -> 1 outer
        u = cu - side * hw + side * 2 * hw * t
        v = cv + inner + (outer - inner) * t + arch * math.sin(math.pi * t)
        pts.append((u, v))
    pen.taper(pts, INK, w0, w1)


def closed_line(pen, side, cu, cv, curve, hw=0.055, width=0.017):
    pen.line(arc(cu, cv, hw, curve, sign=1), INK, width)


def draw_eyes(name):
    """The eye shapes only; brows are drawn by draw_brows."""
    pen = Pen()
    for side in (-1, 1):
        cu = 0.5 + side * EYE_DU
        cv = EYE_CV
        if name == "open":
            eye_shape(pen, side, cu, cv)
        elif name == "happy":
            eye_shape(pen, side, cu, cv, k_top=0.95, k_bot=-0.35)
        elif name == "closed":
            closed_line(pen, side, cu, cv - 0.01, -0.022)
        elif name == "closed_happy":
            closed_line(pen, side, cu, cv, 0.034)
        elif name == "closed_sad":
            closed_line(pen, side, cu, cv - 0.012, -0.026)
        elif name == "sad":
            eye_shape(pen, side, cu, cv - 0.004, k_top=0.9, tilt_out=-0.45)
        elif name == "sad_wet":
            eye_shape(pen, side, cu, cv - 0.004, hw=0.056, hh=0.078, k_top=0.92, tilt_out=-0.4, wet=True)
        elif name == "wide":
            eye_shape(pen, side, cu, cv + 0.006, hw=0.06, hh=0.088, k_top=1.08, k_bot=1.0, lash=0.014)
        elif name == "worried":
            eye_shape(pen, side, cu, cv, k_top=0.95, tilt_in=0.15)
        elif name == "angry":
            eye_shape(pen, side, cu, cv, k_top=0.85, tilt_in=-0.55)
        elif name == "determined":
            eye_shape(pen, side, cu, cv, k_top=0.66, tilt_in=-0.2)
        elif name == "soft":
            eye_shape(pen, side, cu, cv - 0.004, k_top=0.56, k_bot=0.95)
        elif name == "half":
            eye_shape(pen, side, cu, cv - 0.01, k_top=0.32, k_bot=0.9)
        elif name == "grumpy":
            eye_shape(pen, side, cu, cv - 0.006, k_top=0.48, tilt_in=-0.25)
        elif name == "shut_tight":
            u0 = cu - side * 0.05
            pen.line([(u0, cv + 0.035), (cu + side * 0.045, cv), (u0, cv - 0.035)], INK, 0.018)
        elif name == "look_up":
            eye_shape(pen, side, cu, cv + 0.004, k_top=1.02)
        elif name == "squint":
            # laughing or suspicious: a narrow eye pushed up by the cheek
            eye_shape(pen, side, cu, cv + 0.004, hw=0.056, k_top=0.42, k_bot=-0.12, lash=0.019)
        elif name == "wide_wet":
            eye_shape(pen, side, cu, cv + 0.006, hw=0.062, hh=0.09, k_top=1.06, k_bot=1.0, lash=0.014, wet=True)
        elif name == "wince":
            # screwed shut, harder on one side: pain, a sob held in
            u0 = cu - side * 0.05
            dz = 0.042 if side < 0 else 0.03
            pen.line([(u0, cv + dz), (cu + side * 0.05, cv + 0.004), (u0, cv - dz * 0.8)], INK, 0.02)
            pen.line([(cu - side * 0.03, cv - 0.05), (cu + side * 0.03, cv - 0.046)], INK, 0.008)
        elif name == "tired":
            eye_shape(pen, side, cu, cv - 0.014, k_top=0.38, k_bot=0.85, tilt_out=-0.35)
            pen.line(arc(cu, cv + 0.012, 0.05, -0.006), INK, 0.008)
        elif name == "glare":
            eye_shape(pen, side, cu, cv - 0.004, hw=0.056, k_top=0.55, tilt_in=-0.75, lash=0.02)
    return pen.done()


# Each brow: (height above the eye's brow line, inner, outer, arch, start width, end width).
# The first fifteen are exactly the brows the old eye cells carried (acting.BROW_OF).
BROW_SHAPES = {
    "neutral": (0.0, 0.0, -0.004, 0.012, 0.024, 0.012),
    "happy": (0.01, 0.0, -0.006, 0.012, 0.024, 0.012),
    "low": (-0.008, 0.0, -0.006, 0.012, 0.024, 0.012),
    "low_happy": (0.012, 0.0, -0.004, 0.012, 0.024, 0.012),
    "sad": (-0.004, 0.034, -0.014, -0.004, 0.024, 0.012),
    "sad_soft": (0.02, 0.018, 0.002, 0.012, 0.024, 0.012),
    "raised": (0.038, 0.006, 0.0, 0.02, 0.024, 0.012),
    "worried": (0.012, 0.03, -0.006, -0.006, 0.024, 0.012),
    "angry": (-0.012, -0.03, 0.012, 0.0, 0.028, 0.012),
    "determined": (-0.016, -0.012, 0.0, 0.002, 0.026, 0.012),
    "soft": (-0.002, 0.008, -0.01, 0.006, 0.024, 0.012),
    "flat": (-0.008, 0.0, -0.01, 0.012, 0.024, 0.012),
    "grumpy": (-0.024, -0.018, -0.002, 0.0, 0.032, 0.02),
    "pained": (-0.006, 0.03, -0.02, -0.006, 0.024, 0.012),
}


def draw_brows(name):
    pen = Pen()
    if name == "none":
        return pen.done()
    for side in (-1, 1):
        cu = 0.5 + side * EYE_DU
        bv = EYE_CV + 0.118
        if name == "skeptical":
            # one brow up, the other down: doubt
            dz, inner, outer, ar, w0, w1 = BROW_SHAPES["raised" if side > 0 else "determined"]
        else:
            dz, inner, outer, ar, w0, w1 = BROW_SHAPES[name]
        brow(pen, side, cu, bv + dz, inner, outer, arch=ar, w0=w0, w1=w1)
    return pen.done()


def draw_pupil(name):
    pen = Pen()
    for side in (-1, 1):
        cu = 0.5 + side * EYE_DU
        cv = PUPIL_CV
        if name == "heart":
            from library.builders.mk import heart
            pts = heart(1.0)
            pen.poly([(cu + 0.045 * x * AX, cv - 0.008 + 0.05 * y) for x, y in pts], fill=(222, 52, 84, 255))
            pen.ellipse(cu + 0.014, cv + 0.012, 0.009, 0.01, WHITE)
            continue
        if name == "dot":
            pen.ellipse(cu, cv, 0.018, 0.022, (24, 16, 16, 255))
            continue
        pen.ellipse(cu, cv, 0.041, 0.05, (38, 26, 24, 255))
        pen.ellipse(cu, cv, 0.03, 0.037, (20, 14, 14, 255))
        pen.ellipse(cu + 0.016, cv + 0.02, 0.013, 0.014, WHITE)
        pen.ellipse(cu - 0.014, cv - 0.022, 0.006, 0.006, (255, 255, 255, 230))
        if name == "sparkle":
            # starry eyes: a bigger shine, a second one and a little star
            pen.ellipse(cu + 0.017, cv + 0.021, 0.018, 0.019, WHITE)
            pen.ellipse(cu - 0.016, cv - 0.018, 0.01, 0.011, WHITE)
            for k in range(4):
                a = math.pi / 2 * k
                pen.poly([(cu - 0.004, cv + 0.002), (cu + 0.012 * math.cos(a) * AX, cv + 0.012 * math.sin(a) + 0.002),
                          (cu + 0.004, cv + 0.002)], fill=(255, 255, 255, 220))
    return pen.done()


def draw_pupils():
    """The default pupil cell (kept for callers that want the one picture)."""
    return draw_pupil("normal")


# ------------------------------------------------------------------ mouths
def open_mouth(pen, pts, tongue=True, teeth_top=False, teeth_bot=False):
    pen.poly(pts, fill=MOUTH_IN)
    us = [p[0] for p in pts]
    vs = [p[1] for p in pts]
    cu = (min(us) + max(us)) / 2
    if tongue:
        pen.ellipse(cu, min(vs) + (max(vs) - min(vs)) * 0.22, (max(us) - min(us)) / AX * 0.3, (max(vs) - min(vs)) * 0.28, TONGUE)
    if teeth_top:
        top = max(vs)
        pen.poly([(min(us) + 0.012, top - 0.004), (max(us) - 0.012, top - 0.004), (max(us) - 0.02, top - 0.022), (min(us) + 0.02, top - 0.022)], fill=TEETH)
    if teeth_bot:
        bot = min(vs)
        pen.poly([(min(us) + 0.02, bot + 0.004), (max(us) - 0.02, bot + 0.004), (max(us) - 0.026, bot + 0.018), (min(us) + 0.026, bot + 0.018)], fill=TEETH)
    pen.poly(pts, outline=INK, width=0.011)


def ellipse_pts(cu, cv, ru, rv, n=40):
    return [(cu + ru * math.cos(2 * math.pi * i / n) * AX, cv + rv * math.sin(2 * math.pi * i / n)) for i in range(n)]


def draw_mouth(name):
    pen = Pen()
    cu, cv = 0.5, MOUTH_CV
    W = 0.016
    if name == "flat":
        pen.line([(cu - 0.05, cv), (cu + 0.05, cv)], INK, W)
    elif name == "smile":
        pen.line(arc(cu, cv + 0.012, 0.075, 0.034), INK, W)
    elif name == "grin":
        top = [(cu - 0.085 + 0.17 * i / 20, cv + 0.02 - 0.006 * math.sin(math.pi * i / 20)) for i in range(21)]
        bot = [(cu + 0.085 - 0.17 * i / 20, cv + 0.02 - 0.075 * math.sin(math.pi * i / 20) ** 0.8) for i in range(21)]
        open_mouth(pen, top + bot, teeth_top=True)
    elif name == "frown":
        pen.line(arc(cu, cv - 0.018, 0.065, -0.03), INK, W)
    elif name == "wobble":
        pts = [(cu - 0.07 + 0.14 * i / 30, cv - 0.012 + 0.022 * math.sin(math.pi * i / 30) + 0.007 * math.sin(i * 0.9)) for i in range(31)]
        pen.line(pts, INK, W)
    elif name == "o_small":
        open_mouth(pen, ellipse_pts(cu, cv - 0.004, 0.026, 0.032), tongue=False)
    elif name == "o_big":
        open_mouth(pen, ellipse_pts(cu, cv - 0.018, 0.045, 0.06))
    elif name == "talk_a":
        top = [(cu - 0.06 + 0.12 * i / 20, cv + 0.012 + 0.006 * math.sin(math.pi * i / 20)) for i in range(21)]
        bot = [(cu + 0.06 - 0.12 * i / 20, cv + 0.012 - 0.06 * math.sin(math.pi * i / 20) ** 0.7) for i in range(21)]
        open_mouth(pen, top + bot, teeth_top=True)
    elif name == "talk_e":
        top = [(cu - 0.068 + 0.136 * i / 20, cv + 0.008 + 0.004 * math.sin(math.pi * i / 20)) for i in range(21)]
        bot = [(cu + 0.068 - 0.136 * i / 20, cv + 0.008 - 0.03 * math.sin(math.pi * i / 20) ** 0.7) for i in range(21)]
        open_mouth(pen, top + bot, tongue=False, teeth_top=True)
    elif name == "talk_o":
        open_mouth(pen, ellipse_pts(cu, cv - 0.01, 0.034, 0.045))
    elif name == "smirk":
        pts = [(cu - 0.05 + 0.11 * i / 20, cv - 0.004 + 0.028 * (i / 20) ** 2) for i in range(21)]
        pen.line(pts, INK, W)
    elif name == "grit":
        top = [(cu - 0.07, cv + 0.016), (cu + 0.07, cv + 0.016)]
        bot = [(cu + 0.066, cv - 0.022), (cu - 0.066, cv - 0.022)]
        pen.poly(top + bot, fill=TEETH)
        for k in range(1, 6):
            u = cu - 0.07 + 0.14 * k / 6
            pen.line([(u, cv + 0.014), (u, cv - 0.02)], (150, 140, 140, 255), 0.004)
        pen.line([(cu - 0.068, cv - 0.003), (cu + 0.068, cv - 0.003)], (150, 140, 140, 255), 0.004)
        pen.poly(top + bot, outline=INK, width=0.012)
    elif name == "bawl":
        # the ugly cry: wide open, corners dragged down, top lip wobbling
        top = [(cu - 0.08 + 0.16 * i / 24, cv + 0.012 + 0.012 * math.sin(math.pi * i / 24) + 0.006 * math.sin(i * 1.3)) for i in range(25)]
        bot = [(cu + 0.095 - 0.19 * i / 24, cv - 0.03 - 0.06 * math.sin(math.pi * i / 24) ** 0.6 - 0.012) for i in range(25)]
        open_mouth(pen, [(cu - 0.098, cv - 0.04)] + top + [(cu + 0.098, cv - 0.04)] + bot, teeth_top=True)
    elif name == "gasp":
        open_mouth(pen, ellipse_pts(cu, cv - 0.022, 0.04, 0.068), tongue=True, teeth_top=True)
    elif name == "teeth_smile":
        top = [(cu - 0.085 + 0.17 * i / 20, cv + 0.026 - 0.012 * math.sin(math.pi * i / 20)) for i in range(21)]
        bot = [(cu + 0.085 - 0.17 * i / 20, cv + 0.024 - 0.05 * math.sin(math.pi * i / 20) ** 0.8) for i in range(21)]
        pen.poly(top + bot, fill=TEETH)
        pen.line([(cu - 0.075, cv + 0.002 + 0.0), (cu, cv - 0.006), (cu + 0.075, cv + 0.002)], (150, 140, 140, 255), 0.004)
        pen.poly(top + bot, outline=INK, width=0.012)
    elif name == "wavy":
        pts = [(cu - 0.07 + 0.14 * i / 40, cv - 0.004 + 0.012 * math.sin(i * math.pi / 5)) for i in range(41)]
        pen.line(pts, INK, W * 0.9)
    elif name == "pout":
        pen.ellipse(cu, cv - 0.006, 0.024, 0.018, (196, 96, 104, 255), outline=INK, width=0.011)
        pen.line(arc(cu, cv + 0.004, 0.02, -0.008), INK, 0.008)
    elif name == "smile_open":
        top = [(cu - 0.075 + 0.15 * i / 20, cv + 0.022) for i in range(21)]
        bot = [(cu + 0.075 - 0.15 * i / 20, cv + 0.022 - 0.07 * math.sin(math.pi * i / 20) ** 0.75) for i in range(21)]
        open_mouth(pen, top + bot, teeth_top=True)
    elif name == "grimace":
        top = [(cu - 0.075, cv + 0.012), (cu + 0.075, cv + 0.012)]
        bot = [(cu + 0.09, cv - 0.03), (cu + 0.05, cv - 0.022), (cu - 0.05, cv - 0.022), (cu - 0.09, cv - 0.03)]
        pen.poly(top + bot, fill=TEETH)
        for k in range(1, 7):
            u = cu - 0.075 + 0.15 * k / 7
            pen.line([(u, cv + 0.01), (u, cv - 0.022)], (150, 140, 140, 255), 0.004)
        pen.line([(cu - 0.08, cv - 0.006), (cu + 0.08, cv - 0.006)], (150, 140, 140, 255), 0.004)
        pen.poly(top + bot, outline=INK, width=0.012)
    elif name == "tongue":
        pen.line(arc(cu, cv + 0.012, 0.07, 0.03), INK, W)
        pen.ellipse(cu + 0.022, cv - 0.022, 0.024, 0.03, TONGUE, outline=INK, width=0.009)
        pen.line([(cu + 0.022, cv - 0.006), (cu + 0.022, cv - 0.03)], (190, 80, 90, 255), 0.005)
        pen.line(arc(cu, cv + 0.012, 0.07, 0.03), INK, W)
    elif name == "soft_smile":
        pen.line(arc(cu, cv + 0.008, 0.05, 0.02), INK, W * 0.9)
    elif name == "flat_small":
        pen.line([(cu - 0.03, cv), (cu + 0.03, cv)], INK, W * 0.9)
    elif name == "frown_small":
        pen.line(arc(cu, cv - 0.012, 0.042, -0.018), INK, W * 0.9)
    elif name == "shout":
        top = [(cu - 0.075 + 0.15 * i / 20, cv + 0.01 - 0.012 * math.sin(math.pi * i / 20)) for i in range(21)]
        bot = [(cu + 0.06 - 0.12 * i / 20, cv - 0.07 - 0.012 * math.sin(math.pi * i / 20)) for i in range(21)]
        open_mouth(pen, top + bot, teeth_top=True)
    return pen.done()


# ------------------------------------------------------------------ extras
def tear_stream(pen, cu, cv, side):
    pts = [(cu + side * 0.01 + side * 0.008 * math.sin(i * 0.5), cv - 0.06 - 0.36 * i / 20) for i in range(21)]
    pen.taper(pts, TEAR, 0.026, 0.04)
    pen.line([(u - side * 0.006, v) for u, v in pts[2:16]], (235, 248, 255, 200), 0.006)
    pen.ellipse(cu, cv - 0.06, 0.045, 0.014, TEAR)


def draw_extra(name):
    pen = Pen()
    if name == "tears":
        for side in (-1, 1):
            tear_stream(pen, 0.5 + side * EYE_DU + side * 0.012, EYE_CV, side)
        return pen.done()
    if name == "tear_drop":
        cu, cv = 0.5 - EYE_DU - 0.01, EYE_CV - 0.13
        pen.ellipse(cu, cv, 0.017, 0.022, TEAR)
        pen.poly([(cu - 0.015, cv + 0.008), (cu + 0.015, cv + 0.008), (cu, cv + 0.05)], fill=TEAR)
        pen.ellipse(cu + 0.005, cv + 0.006, 0.005, 0.006, (245, 252, 255, 230))
        for side in (-1, 1):
            u = 0.5 + side * EYE_DU
            pen.line([(u - 0.04, EYE_CV - 0.068), (u + 0.04, EYE_CV - 0.068)], (150, 210, 255, 160), 0.01)
        return pen.done()
    if name == "blush":
        for side in (-1, 1):
            pen.ellipse(0.5 + side * 0.17, 0.44, 0.06, 0.03, (255, 120, 135, 120))
        return pen.done(blur=10)
    if name == "blush_big":
        soft = Pen()
        for side in (-1, 1):
            soft.ellipse(0.5 + side * 0.18, 0.445, 0.085, 0.042, (255, 96, 120, 165))
        im = soft.done(blur=12)
        for side in (-1, 1):
            for k in range(3):
                u = 0.5 + side * (0.14 + 0.03 * k)
                pen.line([(u + 0.012, 0.47), (u - 0.008, 0.425)], (220, 70, 96, 200), 0.007)
        top = pen.done()
        im.alpha_composite(top)
        return im
    if name == "ugly_tears":
        for side in (-1, 1):
            cu = 0.5 + side * EYE_DU + side * 0.01
            for off, w in ((0.0, 1.0), (side * 0.035, 0.7)):
                pts = [(cu + off + side * 0.012 * math.sin(i * 0.6), EYE_CV - 0.05 - 0.42 * i / 20) for i in range(21)]
                pen.taper(pts, TEAR, 0.04 * w, 0.055 * w)
                pen.line([(u - side * 0.008, v) for u, v in pts[2:16]], (235, 248, 255, 210), 0.007)
            pen.ellipse(cu - side * 0.005, EYE_CV - 0.055, 0.07, 0.02, TEAR)
            for k in range(3):
                u = cu + side * (0.09 + 0.03 * k)
                v = EYE_CV + 0.01 - 0.03 * k
                pen.ellipse(u, v, 0.012, 0.015, TEAR)
        return pen.done()
    if name == "sweat":
        cu, cv = 0.5 + 0.25, 0.66
        drop = [(cu + 0.03 * math.sin(a) * AX * (1 - 0.5 * (1 + math.cos(a)) * 0.0), cv - 0.03 + 0.03 * math.cos(a)) for a in [i * math.tau / 32 for i in range(32)]]
        drop = [(u, v) for (u, v) in drop if v <= cv - 0.03] + [(cu, cv + 0.05)]
        pen.poly(drop, fill=(170, 222, 255, 245), outline=(60, 120, 180, 255), width=0.007)
        pen.ellipse(cu - 0.01, cv - 0.036, 0.007, 0.012, (255, 255, 255, 240))
        return pen.done()
    if name == "anger_vein":
        # the cartoon cross-popping vein: four brackets bulging towards their centre
        cu, cv = 0.5 - 0.24, 0.74
        red = (214, 40, 46, 255)
        d, r = 0.036, 0.028
        for qx, qy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            ou, ov = cu + qx * d * AX, cv + qy * d
            a0 = math.atan2(-qy, -qx)
            pts = [(ou + r * math.cos(a0 + da) * AX, ov + r * math.sin(a0 + da)) for da in [(-0.75 + 1.5 * i / 10) for i in range(11)]]
            pen.line(pts, red, 0.014)
        return pen.done()
    if name == "gloom":
        # a cold shadow over the brow, fading down the face, with hanging lines
        im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
        px = im.load()
        for y in range(CELL):
            v = 1 - y / CELL
            k = max(0.0, min(1.0, (v - 0.5) / 0.22))
            for x in range(CELL):
                u = x / CELL
                edge = max(0.0, min(1.0, (0.3 - abs(u - 0.5)) / 0.08))
                a = int(175 * k * edge)
                if a:
                    px[x, y] = (70, 70, 150, a)
        for k in range(7):
            u = 0.3 + 0.4 * k / 6
            pen.line([(u, 0.76), (u, 0.6 - 0.03 * (k % 2))], (50, 50, 110, 215), 0.01)
        im.alpha_composite(pen.done())
        return im
    if name == "dark_circles":
        for side in (-1, 1):
            cu = 0.5 + side * EYE_DU
            pen.line(arc(cu, EYE_CV - 0.075, 0.045, -0.012), (110, 80, 120, 150), 0.012)
            pen.line(arc(cu, EYE_CV - 0.095, 0.035, -0.01), (110, 80, 120, 100), 0.008)
        return pen.done(blur=2)
    if name == "sniffle":
        pen.ellipse(0.5 + 0.03, 0.43, 0.022, 0.024, (200, 230, 255, 150), outline=(140, 190, 230, 220), width=0.005)
        pen.ellipse(0.5 + 0.024, 0.438, 0.006, 0.006, (255, 255, 255, 220))
        for side in (-1, 1):
            pen.line([(0.5 + side * 0.22, 0.5), (0.5 + side * 0.25, 0.46)], (230, 245, 255, 180), 0.006)
        return pen.done()
    if name == "sparkle":
        for (u, v, r) in ((0.24, 0.8, 0.03), (0.78, 0.74, 0.024), (0.72, 0.9, 0.016)):
            pts = []
            for i in range(8):
                a = math.pi / 4 * i
                rr = r if i % 2 == 0 else r * 0.28
                pts.append((u + rr * math.cos(a) * AX, v + rr * math.sin(a)))
            pen.poly(pts, fill=(255, 236, 120, 255), outline=(200, 150, 40, 255), width=0.004)
        return pen.done()
    return pen.done()


def atlas(cells, grid):
    im = Image.new("RGBA", (CELL * grid, CELL * grid), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        im.paste(c, ((i % grid) * CELL, (i // grid) * CELL))
    return im


def build_atlases(out_dir):
    """Write the face atlases; returns {layer: path} (the cell grid of each is GRID[layer])."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    layers = (("eyes", [draw_eyes(n) for n in EYES]), ("brows", [draw_brows(n) for n in BROWS]),
              ("mouths", [draw_mouth(n) for n in MOUTHS]), ("extras", [draw_extra(n) for n in EXTRAS]),
              ("pupils", [draw_pupil(n) for n in PUPILS]))
    for name, cells in layers:
        p = out_dir / f"face_{name}.png"
        atlas(cells, GRID[name]).save(p)
        paths[name] = p
    return paths


def draw_detail(look, path):
    """Per-character static face details: moustache, beard shadow, wrinkles, freckles."""
    pen = Pen()
    any_ = False

    def rgba(hexs, a=255):
        h = hexs.lstrip("#")
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
    if look.get("beard"):
        any_ = True
        c = rgba(look["beard"], 110)
        pts = [(0.30, 0.42), (0.36, 0.24), (0.5, 0.17), (0.64, 0.24), (0.70, 0.42), (0.62, 0.30), (0.5, 0.27), (0.38, 0.30)]
        pen.poly(pts, fill=c)
        pen.poly([(0.44, 0.40), (0.56, 0.40), (0.58, 0.385), (0.42, 0.385)], fill=rgba(look["beard"], 150))
    if look.get("mustache"):
        any_ = True
        c = rgba(look["mustache"])
        for side in (-1, 1):
            pts = [(0.5 + side * (0.008 + 0.075 * i / 12), MOUTH_CV + 0.05 - 0.012 * (i / 12) ** 1.6 + 0.008 * math.sin(math.pi * i / 12)) for i in range(13)]
            pen.taper(pts, c, 0.036, 0.016)
        pen.taper([(0.5 + 0.07 * (i / 12 - 0.5) * 2, MOUTH_CV + 0.058) for i in range(13)], rgba(look["mustache"], 255), 0.02, 0.02)
    if look.get("wrinkles"):
        any_ = True
        c = (120, 70, 55, 120)
        for k in range(2):
            pen.line(arc(0.5, 0.80 + 0.03 * k, 0.09 - 0.02 * k, -0.008), c, 0.006)
        for side in (-1, 1):
            u = 0.5 + side * (EYE_DU + 0.07)
            pen.line([(u, EYE_CV + 0.01), (u + side * 0.02, EYE_CV + 0.02)], c, 0.005)
            pen.line([(u, EYE_CV - 0.01), (u + side * 0.02, EYE_CV - 0.02)], c, 0.005)
            pen.line(arc(0.5 + side * 0.1, MOUTH_CV + 0.02, 0.012, 0.03 * side * 0), c, 0.005)
    if look.get("freckles"):
        any_ = True
        for i, (u, v) in enumerate([(0.33, 0.45), (0.36, 0.43), (0.31, 0.42), (0.67, 0.45), (0.64, 0.43), (0.69, 0.42)]):
            pen.ellipse(u, v, 0.006, 0.006, (150, 90, 60, 160))
    im = pen.done()
    im.save(path)
    return any_
