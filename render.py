#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.

Builds the pilot video procedurally: every pixel and every sound is
generated here from a fixed seed -- nebula skies, chrome geometry, glowing
sigils, synth pads and one hooded traveller who opens the film and is
remembered by its last shot. Nothing is borrowed: no clips, art, music,
logos or characters from anywhere else.

Run:  MAKEFUN_OUTPUT_DIR=<repo dir> python3 render.py
Writes video.mp4 (720x1280, 24 fps, 48 s) and audio.wav next to it.
Deterministic: same seed, same bytes.
"""

import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DUR = 48
NFRAMES = FPS * DUR
SHOTS = 8
SHOT_LEN = DUR // SHOTS          # 6 s per shot
SHOT_FRAMES = FPS * SHOT_LEN     # 144 frames per shot
SEED = 20261207

OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
VIDEO_PATH = os.path.join(OUT_DIR, "video.mp4")
AUDIO_PATH = os.path.join(OUT_DIR, "audio.wav")

# ---------------------------------------------------------------- palettes
INK = (8, 6, 18)                 # near-black silhouette
VIOLET = (75, 29, 122)
MAGENTA = (255, 46, 136)
PINK = (255, 122, 217)
CYAN = (55, 230, 255)
TEAL = (25, 194, 184)
GOLD = (255, 209, 102)
SILVER = (223, 232, 255)
LILAC = (196, 160, 255)

NEBULA_STOPS = [                 # position -> colour, deep space to glow
    (0.00, (10, 5, 26)),
    (0.30, (38, 12, 68)),
    (0.55, (96, 26, 110)),
    (0.75, (178, 44, 128)),
    (0.90, (255, 110, 170)),
    (1.00, (255, 214, 150)),
]
TEAL_STOPS = [
    (0.00, (4, 10, 30)),
    (0.30, (10, 38, 66)),
    (0.55, (16, 88, 110)),
    (0.75, (30, 160, 165)),
    (0.90, (90, 220, 210)),
    (1.00, (220, 255, 230)),
]
DUSK_STOPS = [
    (0.00, (12, 6, 30)),
    (0.30, (48, 16, 78)),
    (0.55, (110, 34, 110)),
    (0.75, (200, 70, 130)),
    (0.90, (255, 140, 120)),
    (1.00, (255, 220, 160)),
]


def palette_map(field, stops):
    """Map a 0..1 float field through a colour gradient -> uint8 RGB array."""
    pos = np.array([s[0] for s in stops])
    cols = np.array([s[1] for s in stops], dtype=np.float64)
    out = np.zeros(field.shape + (3,), dtype=np.float64)
    for c in range(3):
        out[..., c] = np.interp(field, pos, cols[:, c])
    return np.clip(out, 0, 255).astype(np.uint8)


def noise_field(seed, w, h, octaves=4):
    """Smooth multi-octave value noise in 0..1, via bicubic upsampling."""
    rng = np.random.default_rng(seed)
    field = np.zeros((h, w), dtype=np.float64)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        gw, gh = 3 * (2 ** o), 5 * (2 ** o)
        grid = rng.random((gh + 1, gw + 1))
        img = Image.fromarray((grid * 255).astype(np.uint8))
        img = img.resize((w, h), Image.BICUBIC)
        field += amp * (np.asarray(img, dtype=np.float64) / 255.0)
        total += amp
        amp *= 0.5
    return field / total


def nebula_base(seed, stops, star_n=260, star_seed=0):
    """A nebula sky: gradient-mapped noise, soft clouds, stars."""
    f = noise_field(seed, W, H, octaves=4)
    f = f ** 1.35
    # large soft clouds on top of the fine noise
    big = noise_field(seed + 77, W, H, octaves=2)
    f = np.clip(0.65 * f + 0.55 * big, 0, 1)
    arr = palette_map(f, stops)
    img = Image.fromarray(arr)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    draw = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(star_seed)
    for _ in range(star_n):
        x = float(rng.uniform(0, W))
        y = float(rng.uniform(0, H))
        r = float(rng.uniform(0.6, 2.2))
        b = int(rng.uniform(140, 255))
        col = (b, b, min(255, b + 20), int(rng.uniform(120, 235)))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r > 1.7:  # bright stars get a cross sparkle
            draw.line([x - r * 3, y, x + r * 3, y], fill=col, width=1)
            draw.line([x, y - r * 3, x, y + r * 3], fill=col, width=1)
    return img


def glow_sprite(size, colour):
    """Radial glow sprite (RGBA) tinted with colour, white-hot core."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    d = np.sqrt((x - size / 2) ** 2 + (y - size / 2) ** 2) / (size / 2)
    a = np.clip(1.0 - d, 0, 1) ** 2.2
    core = np.clip(1.0 - d * 2.4, 0, 1)
    rgb = np.zeros((size, size, 3), dtype=np.float64)
    for c in range(3):
        rgb[..., c] = colour[c] * (1 - core) + 255 * core
    rgba = np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def chrome_gradient(w, h, seed):
    """Brushed-chrome gradient: silver bands rippled with blue and pink."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    ripple = 0.5 + 0.5 * np.sin((y * 9 + 0.35 * np.sin(x * 12 + seed)) * math.pi)
    base = 0.35 + 0.65 * (1 - y)
    grad = np.zeros((h, w, 3), dtype=np.float64)
    grad[..., 0] = 200 + 55 * ripple * base
    grad[..., 1] = 205 + 45 * (1 - ripple) * base
    grad[..., 2] = 235 + 20 * ripple
    grad[..., 0] = np.clip(grad[..., 0] + 40 * np.sin(y * 22), 0, 255)
    grad[..., 2] = np.clip(grad[..., 2] + 30 * np.sin(y * 22 + 1.2), 0, 255)
    return Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8))


def chrome_shape(base_img, polygon, seed, outline=None):
    """Fill a polygon with chrome and paste it onto base_img."""
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    grad = chrome_gradient(W, H, seed)
    base_img.paste(grad, (0, 0), mask)
    if outline:
        ImageDraw.Draw(base_img).line(polygon + [polygon[0]],
                                      fill=outline, width=3)
    return base_img


def ridge(img, y_base, amp, seed, colour=(12, 8, 26)):
    """A dark mountain ridge silhouette along the bottom of the frame."""
    rng = np.random.default_rng(seed)
    pts = [(0, H)]
    xs = np.linspace(0, W, 14)
    for x in xs:
        pts.append((float(x), y_base - rng.uniform(0, amp)
                    - amp * 0.4 * math.sin(x / W * math.pi * 2.2)))
    pts.append((W, H))
    ImageDraw.Draw(img).polygon(pts, fill=colour)
    return img


def draw_traveller(ov, x, y, s, bob=0.0, rim=MAGENTA, orb=False,
                   reach=False):
    """The hooded traveller: one silhouette, same in every shot.

    (x, y) is the ground point under the cloak; s is the figure height.
    bob shifts the cloak hem; reach raises one arm toward the sky.
    """
    d = ImageDraw.Draw(ov, "RGBA")
    # rim light first, offset up-left, then the black body on top
    for dx, dy, col in ((-3, -3, rim + (150,)), (0, 0, INK + (255,))):
        # cloak: flared, wavy hem
        hem = y + bob
        cloak = [(x - 0.30 * s + dx, y - 1.05 * s + dy),
                 (x + 0.30 * s + dx, y - 1.05 * s + dy),
                 (x + 0.52 * s + dx, hem + dy),
                 (x + 0.26 * s + dx, hem - 0.06 * s + dy),
                 (x + 0.00 * s + dx, hem + 0.02 * s + dy),
                 (x - 0.26 * s + dx, hem - 0.06 * s + dy),
                 (x - 0.52 * s + dx, hem + dy)]
        d.polygon(cloak, fill=col)
        # shoulders + hood
        d.ellipse([x - 0.34 * s + dx, y - 1.42 * s + dy,
                   x + 0.34 * s + dx, y - 0.95 * s + dy], fill=col)
        hood = [(x - 0.30 * s + dx, y - 1.30 * s + dy),
                (x + 0.30 * s + dx, y - 1.30 * s + dy),
                (x + 0.16 * s + dx, y - 1.78 * s + dy),
                (x + 0.02 * s + dx, y - 1.98 * s + dy),
                (x - 0.14 * s + dx, y - 1.72 * s + dy)]
        d.polygon(hood, fill=col)
        # face shadow inside the hood
        d.ellipse([x - 0.15 * s + dx, y - 1.52 * s + dy,
                   x + 0.15 * s + dx, y - 1.22 * s + dy],
                  fill=(2, 1, 6, 255))
        # staff in the right hand, orb on top when asked
        sx = x + 0.44 * s + dx
        d.line([sx, y - 1.15 * s + dy, sx, y + 0.05 * s + dy],
               fill=col, width=max(3, int(0.045 * s)))
        if orb or reach:
            oy = y - 1.28 * s + dy
            d.ellipse([sx - 0.13 * s, oy - 0.13 * s,
                       sx + 0.13 * s, oy + 0.13 * s], fill=col)
    if reach:  # left arm raised toward the sky
        ax = x - 0.34 * s
        d.line([ax, y - 1.05 * s, ax - 0.55 * s, y - 1.75 * s],
               fill=INK + (255,), width=max(4, int(0.06 * s)))
    return ov


def draw_sigil(ov, cx, cy, r, rot, colour, width=4, alpha=235):
    """A glowing circular sigil: rings, heptagram, ticks and vertex dots."""
    d = ImageDraw.Draw(ov, "RGBA")
    col = colour + (alpha,)
    faint = colour + (max(60, alpha - 90),)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=width)
    d.ellipse([cx - 0.72 * r, cy - 0.72 * r,
               cx + 0.72 * r, cy + 0.72 * r], outline=faint, width=3)
    d.ellipse([cx - 0.16 * r, cy - 0.16 * r,
               cx + 0.16 * r, cy + 0.16 * r], outline=col, width=3)
    pts = []
    for k in range(7):
        a = rot + k * 2 * math.pi / 7
        pts.append((cx + 0.72 * r * math.cos(a), cy + 0.72 * r * math.sin(a)))
    d.polygon(pts, outline=col, width=3)
    for k in range(7):  # star lines vertex -> second-next vertex
        a1 = rot + k * 2 * math.pi / 7
        a2 = rot + (k + 2) * 2 * math.pi / 7
        d.line([cx + 0.72 * r * math.cos(a1), cy + 0.72 * r * math.sin(a1),
                cx + 0.72 * r * math.cos(a2), cy + 0.72 * r * math.sin(a2)],
               fill=faint, width=2)
    for k in range(12):
        a = rot * 0.5 + k * math.pi / 6
        x1, y1 = cx + 0.86 * r * math.cos(a), cy + 0.86 * r * math.sin(a)
        x2, y2 = cx + 0.97 * r * math.cos(a), cy + 0.97 * r * math.sin(a)
        d.line([x1, y1, x2, y2], fill=faint, width=3)
    for k in range(7):
        a = rot + k * 2 * math.pi / 7
        px, py = cx + 0.72 * r * math.cos(a), cy + 0.72 * r * math.sin(a)
        d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=col)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=col)
    return ov


# ------------------------------------------------------------------- helpers
_GLOW = {}
_SPR_CACHE = {}


def glow(colour):
    if colour not in _GLOW:
        _GLOW[colour] = glow_sprite(256, colour)
    return _GLOW[colour]


def _soft_sprite(colour):
    """Wide soft blob: linear falloff, no white-hot core."""
    key = ("soft", colour)
    if key not in _GLOW:
        size = 256
        y, x = np.mgrid[0:size, 0:size].astype(np.float64)
        d = np.sqrt((x - size / 2) ** 2 + (y - size / 2) ** 2) / (size / 2)
        a = np.clip(1.0 - d, 0, 1)
        rgb = np.zeros((size, size, 3), dtype=np.float64)
        for c in range(3):
            rgb[..., c] = colour[c]
        rgba = np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)
        _GLOW[key] = Image.fromarray(rgba, "RGBA")
    return _GLOW[key]


def _resized(sprite, size, alpha):
    key = (id(sprite), size, alpha)
    if key not in _SPR_CACHE:
        spr = sprite.resize((size, size), Image.BICUBIC)
        if alpha < 255:
            a = spr.split()[3].point(lambda v: v * alpha // 255)
            spr.putalpha(a)
        _SPR_CACHE[key] = spr
    return _SPR_CACHE[key]


def paste_glow(ov, colour, cx, cy, size, alpha):
    spr = _resized(glow(colour), size, alpha)
    ov.paste(spr, (int(cx - size / 2), int(cy - size / 2)), spr)


def paste_soft(ov, colour, cx, cy, size, alpha):
    """Paste a wide soft colour blob (for aurora ribbons)."""
    spr = _resized(_soft_sprite(colour), size, alpha)
    ov.paste(spr, (int(cx - size / 2), int(cy - size / 2)), spr)


def twinkle_stars(seed, n=48):
    rng = np.random.default_rng(seed)
    return [(float(rng.uniform(0, W)), float(rng.uniform(0, H)),
             float(rng.uniform(1.0, 3.0)), float(rng.uniform(0, 6.28)),
             float(rng.uniform(0.3, 1.2))) for _ in range(n)]


def draw_twinkle(ov, stars, t):
    d = ImageDraw.Draw(ov, "RGBA")
    for x, y, r, ph, sp in stars:
        a = int(110 + 110 * math.sin(2 * math.pi * sp * t + ph))
        if a <= 0:
            continue
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))


def chrome_disc(base_img, cx, cy, r, seed):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    grad = chrome_gradient(W, H, seed)
    base_img.paste(grad, (0, 0), mask)
    # crescent shadow: dark translucent disc offset up-left
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r - 90, cy - r - 110,
                                cx + r - 90, cy + r - 110],
                               fill=(10, 6, 30, 110))
    base_img.paste(Image.alpha_composite(base_img.convert("RGBA"), sh)
                   .convert("RGB"), (0, 0))
    ImageDraw.Draw(base_img).ellipse([cx - r, cy - r, cx + r, cy + r],
                                     outline=(255, 255, 255), width=3)
    return base_img


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------- shots
# Each shot: {"base": PIL image, "zoom": (z0, z1), "pan": (cx0, cy0, cx1, cy1),
#             "dynamic": fn(overlay, t)} with t in [0, 1) inside the shot.

def shot_1():
    base = nebula_base(11, NEBULA_STOPS, star_n=300, star_seed=101)
    base = chrome_disc(base, 580, 1120, 340, 7)
    base = ridge(base, 1150, 80, 21)
    stars = twinkle_stars(201, 40)

    def dynamic(ov, t):
        paste_glow(ov, MAGENTA, 360, 830, 460,
                   int(90 + 40 * math.sin(2 * math.pi * t)))
        draw_twinkle(ov, stars, t)
        draw_traveller(ov, 360, 1140, 210, bob=4 * math.sin(2 * math.pi * t),
                       rim=MAGENTA)
    return {"base": base, "zoom": (1.00, 1.07), "pan": (360, 640, 360, 640),
            "dynamic": dynamic}


def shot_2():
    base = nebula_base(22, TEAL_STOPS, star_n=240, star_seed=102)
    pyr = [(360, 260), (110, 1060), (610, 1060)]
    base = chrome_shape(base, pyr, 8, outline=(230, 245, 255))
    # facet shading: left facet darker, right facet brighter
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(360, 260), (110, 1060), (360, 1060)],
              fill=(16, 10, 48, 90))
    d.polygon([(360, 260), (610, 1060), (360, 1060)],
              fill=(255, 255, 255, 28))
    d.line([(360, 260), (360, 1060)], fill=(255, 255, 255, 200), width=3)
    base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    stars = twinkle_stars(202, 36)

    def dynamic(ov, t):
        ang = 2 * math.pi * t
        ox, oy = 360 + 265 * math.cos(ang), 660 + 150 * math.sin(ang)
        draw_sigil(ov, ox, oy, 85, ang, CYAN, width=3, alpha=200)
        paste_glow(ov, CYAN, ox, oy, 220, 120)
        # floating chrome octahedron above the pyramid
        by = 400 + 26 * math.sin(2 * math.pi * t)
        d = ImageDraw.Draw(ov, "RGBA")
        d.polygon([(560, by - 46), (606, by), (560, by + 46), (514, by)],
                  fill=(225, 235, 255, 235), outline=(255, 255, 255, 255))
        d.line([(560, by - 46), (560, by + 46)], fill=(255, 255, 255, 255),
               width=2)
        draw_twinkle(ov, stars, t)
    return {"base": base, "zoom": (1.00, 1.00), "pan": (360, 660, 360, 580),
            "dynamic": dynamic}


def shot_3():
    base = nebula_base(33, NEBULA_STOPS, star_n=180, star_seed=103)
    arr = (np.asarray(base, dtype=np.float64) * 0.62).astype(np.uint8)
    base = Image.fromarray(arr)
    stars = twinkle_stars(203, 30)

    def dynamic(ov, t):
        pulse = 110 + 50 * math.sin(2 * math.pi * t)
        paste_glow(ov, PINK, 360, 640, 760, int(pulse))
        paste_glow(ov, GOLD, 360, 640, 300, int(pulse * 0.8))
        draw_sigil(ov, 360, 640, 300, 2 * math.pi * t * 0.25,
                   MAGENTA, width=5)
        draw_sigil(ov, 360, 640, 178, -2 * math.pi * t * 0.4,
                   CYAN, width=3, alpha=210)
        draw_sigil(ov, 360, 640, 96, 2 * math.pi * t * 0.6,
                   GOLD, width=3, alpha=200)
        draw_twinkle(ov, stars, t)
    return {"base": base, "zoom": (1.00, 1.12), "pan": (360, 640, 360, 640),
            "dynamic": dynamic}


def shot_4():
    base = nebula_base(44, TEAL_STOPS, star_n=200, star_seed=104)
    # perspective corridor: faint lines converging on a vanishing point
    d = ImageDraw.Draw(base, "RGBA")
    for k in range(-5, 6):
        x0 = 360 + k * 90
        d.line([x0, 1280, 360 + k * 14, 560],
               fill=(120, 220, 255, 115), width=3)
    for k in range(1, 6):
        y = 560 + k * k * 22
        d.line([0, y, 720, y], fill=(120, 220, 255, 70), width=2)
    stars = twinkle_stars(204, 36)
    shard_angles = [a * math.pi / 4 for a in range(8)]

    def dynamic(ov, t):
        d = ImageDraw.Draw(ov, "RGBA")
        # crystal shards rush past the camera
        for k, a in enumerate(shard_angles):
            rr = 120 + 900 * ((t + k / 8.0) % 1.0)
            sx, sy = 360 + rr * math.cos(a), 560 + rr * math.sin(a) * 1.6
            ss = 20 + rr * 0.07
            d.polygon([(sx, sy - ss), (sx + ss * 0.6, sy),
                       (sx, sy + ss), (sx - ss * 0.6, sy)],
                      fill=(215, 232, 255, 225),
                      outline=(255, 255, 255, 255))
        paste_glow(ov, CYAN, 360, 560, 420, 90)
        bob = 9 * abs(math.sin(2 * math.pi * t * 2))
        draw_traveller(ov, 360, 1030, 235, bob=bob, rim=CYAN)
        draw_twinkle(ov, stars, t)
    return {"base": base, "zoom": (1.00, 1.15), "pan": (360, 640, 360, 560),
            "dynamic": dynamic}


def shot_5():
    base = nebula_base(55, TEAL_STOPS, star_n=220, star_seed=105)
    # chrome obelisk rising from the nebula sea
    ob = [(330, 480), (390, 480), (408, 1120), (312, 1120)]
    base = chrome_shape(base, ob, 9, outline=(230, 245, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(360, 480), (390, 480), (408, 1120), (360, 1120)],
              fill=(255, 255, 255, 30))
    d.polygon([(330, 480), (360, 480), (360, 1120), (312, 1120)],
              fill=(16, 10, 48, 90))
    d.polygon([(330, 480), (390, 480), (360, 400)], fill=(240, 244, 255, 255))
    base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    stars = twinkle_stars(205, 34)
    bands = [(300, 46, TEAL, 0.0), (520, 60, MAGENTA, 2.1),
             (760, 40, GOLD, 4.2), (980, 52, CYAN, 1.3)]

    def dynamic(ov, t):
        # aurora ribbons drift across the sky: broad soft blobs laid
        # close together so they merge into continuous luminous bands,
        # plus a thinner brighter core pass down each band's middle
        for y0, amp, col, ph in bands:
            for kx in range(25):
                x = kx * 30.0
                y = (y0 + amp * math.sin(x / 150.0 + ph + 2 * math.pi * t)
                     + 26 * math.sin(2 * math.pi * t + kx))
                paste_soft(ov, col, x, y, 320, 150)
                paste_soft(ov, col, x, y, 170, 120)
        paste_glow(ov, GOLD, 360, 420, 260, 110)
        draw_twinkle(ov, stars, t)
    return {"base": base, "zoom": (1.00, 1.03), "pan": (360, 640, 330, 640),
            "dynamic": dynamic}


def shot_6():
    base = nebula_base(66, DUSK_STOPS, star_n=260, star_seed=106)
    arr = (np.asarray(base, dtype=np.float64) * 0.7).astype(np.uint8)
    base = Image.fromarray(arr)
    base = ridge(base, 1160, 70, 27)
    stars = twinkle_stars(206, 40)

    def dynamic(ov, t):
        pulse = 120 + 55 * math.sin(2 * math.pi * t)
        paste_glow(ov, MAGENTA, 360, 600, 780, int(pulse))
        paste_glow(ov, CYAN, 360, 600, 420, int(pulse * 0.7))
        draw_sigil(ov, 360, 600, 320, 2 * math.pi * t * 0.2,
                   PINK, width=5)
        draw_sigil(ov, 360, 600, 210, -2 * math.pi * t * 0.35,
                   CYAN, width=3, alpha=210)
        # swirling arcs inside the portal
        d = ImageDraw.Draw(ov, "RGBA")
        for k in range(5):
            a0 = 2 * math.pi * t * 0.5 + k * 72
            d.arc([360 - 150, 600 - 150, 360 + 150, 600 + 150],
                  start=a0, end=a0 + 95, fill=(255, 255, 255, 200), width=4)
        # light rays out of the portal
        for k in range(8):
            a = k * math.pi / 4 + 0.3 * math.sin(2 * math.pi * t)
            x2 = 360 + 520 * math.cos(a)
            y2 = 600 + 520 * math.sin(a)
            d.line([360, 600, x2, y2], fill=(255, 150, 220, 42), width=5)
        draw_twinkle(ov, stars, t)
        draw_traveller(ov, 585, 1150, 195, bob=3 * math.sin(2 * math.pi * t),
                       rim=PINK, reach=True)
    return {"base": base, "zoom": (1.00, 1.06), "pan": (360, 640, 360, 600),
            "dynamic": dynamic}


def shot_7():
    base = nebula_base(77, NEBULA_STOPS, star_n=300, star_seed=107)
    base = chrome_disc(base, 360, 470, 250, 10)
    # tilted rings around the planet, drawn as an ellipse of dashes
    d = ImageDraw.Draw(base)
    for k in range(90):
        a = k * 2 * math.pi / 90
        x = 360 + 330 * math.cos(a)
        y = 470 + 92 * math.sin(a)
        if 0 <= x < W and 0 <= y < H:
            d.ellipse([x - 3, y - 3, x + 3, y + 3],
                      fill=(235, 240, 255) if k % 2 == 0 else (150, 170, 220))
    base = ridge(base, 1170, 75, 28)
    stars = twinkle_stars(207, 40)

    def dynamic(ov, t):
        draw_twinkle(ov, stars, t)
        # one shooting star crosses the sky mid-shot
        if 0.25 <= t <= 0.75:
            u = (t - 0.25) / 0.5
            hx, hy = 80 + 560 * u, 180 + 300 * u
            d = ImageDraw.Draw(ov, "RGBA")
            d.line([hx, hy, hx - 90, hy - 48], fill=(255, 255, 255, 230),
                   width=3)
            paste_glow(ov, SILVER, hx, hy, 90, 200)
        draw_traveller(ov, 330, 1180, 150, bob=2 * math.sin(2 * math.pi * t),
                       rim=GOLD)
        paste_glow(ov, GOLD, 360, 470, 500, 70)
    return {"base": base, "zoom": (1.00, 1.05), "pan": (360, 640, 360, 640),
            "dynamic": dynamic}


def shot_8():
    base = nebula_base(88, DUSK_STOPS, star_n=320, star_seed=108)
    base = chrome_disc(base, 580, 1120, 340, 11)
    base = ridge(base, 1150, 80, 29)
    stars = twinkle_stars(208, 44)

    def dynamic(ov, t):
        paste_glow(ov, GOLD, 360, 800, 520, int(120 + 50 * math.sin(
            2 * math.pi * t)))
        # sigil halo behind the traveller's head: remembered at last
        draw_sigil(ov, 360, 800, 150, 2 * math.pi * t * 0.15,
                   GOLD, width=4, alpha=225)
        draw_twinkle(ov, stars, t)
        draw_traveller(ov, 360, 1140, 210, bob=4 * math.sin(2 * math.pi * t),
                       rim=GOLD, orb=True)
        # the staff's orb burns bright
        paste_glow(ov, GOLD, 360 + 0.44 * 210, 1140 - 1.28 * 210, 170, 210)
        if 0.6 <= t <= 0.95:
            u = (t - 0.6) / 0.35
            hx, hy = 90 + 540 * u, 150 + 260 * u
            d = ImageDraw.Draw(ov, "RGBA")
            d.line([hx, hy, hx - 90, hy - 48], fill=(255, 255, 255, 230),
                   width=3)
            paste_glow(ov, SILVER, hx, hy, 90, 200)
    return {"base": base, "zoom": (1.08, 1.00), "pan": (360, 640, 360, 640),
            "dynamic": dynamic}


SHOTS_BUILDERS = [shot_1, shot_2, shot_3, shot_4,
                  shot_5, shot_6, shot_7, shot_8]

# ------------------------------------------------------------------- framing
_y, _x = np.mgrid[0:H, 0:W].astype(np.float64)
VIGNETTE = (1.0 - 0.30 * ((_x - W / 2) ** 2 / (W / 2) ** 2
                          + (_y - H / 2) ** 2 / (H / 2) ** 2) / 2.0)
VIGNETTE = np.clip(VIGNETTE, 0.68, 1.0)[..., None].astype(np.float32)
_RNG = np.random.default_rng(SEED)
GRAIN = _RNG.integers(-7, 8, size=(H, W, 1)).astype(np.int16)


def compose_frame(shot, t, frame_no):
    z0, z1 = shot["zoom"]
    (cx0, cy0, cx1, cy1) = shot["pan"]
    z = lerp(z0, z1, t)
    cx, cy = lerp(cx0, cx1, t), lerp(cy0, cy1, t)
    base = shot["base"]
    if abs(z - 1.0) > 1e-9 or abs(cx - W / 2) > 1 or abs(cy - H / 2) > 1:
        cw, ch = W / z, H / z
        box = (int(cx - cw / 2), int(cy - ch / 2),
               int(cx + cw / 2), int(cy + ch / 2))
        frame = base.crop(box).resize((W, H), Image.BICUBIC)
    else:
        frame = base
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shot["dynamic"](ov, t)
    frame = Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")
    arr = np.asarray(frame, dtype=np.float32)
    arr *= VIGNETTE
    grain = np.roll(GRAIN, shift=(frame_no * 7 % H, frame_no * 13 % W),
                    axis=(0, 1))
    arr += grain
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


# ------------------------------------------------------------------- audio
SR = 44100
# A-minor New Age progression, one chord per shot; the last returns home.
CHORDS = [
    [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
    [87.31, 110.00, 130.81, 164.81],           # Fmaj7
    [130.81, 164.81, 196.00, 246.94, 293.66],  # Cmaj9
    [98.00, 123.47, 146.83, 164.81],           # G6
    [82.41, 98.00, 123.47, 146.83, 185.00],    # Em9
    [87.31, 110.00, 130.81, 164.81],           # Fmaj7
    [146.83, 174.61, 220.00, 261.63, 329.63],  # Dm9
    [110.00, 130.81, 164.81, 196.00, 246.94],  # Am9
]


def synth_audio():
    n = SR * DUR
    t = np.arange(n, dtype=np.float64) / SR
    mix = np.zeros(n, dtype=np.float64)
    # pads: detuned sines per chord tone, slow attack/release, overlapping
    for i, chord in enumerate(CHORDS):
        start = i * SHOT_LEN
        seg = int((SHOT_LEN + 1.5) * SR)
        tt = np.arange(seg, dtype=np.float64) / SR
        env = np.minimum(1.0, tt / 1.5) * np.minimum(
            1.0, (SHOT_LEN + 1.5 - tt) / 1.5)
        env = env * env * (3 - 2 * env)  # smoothstep
        pad = np.zeros(seg, dtype=np.float64)
        for f in chord:
            for det in (-0.997, 1.0, 1.004):
                pad += np.sin(2 * math.pi * f * det * tt)
            pad += 0.30 * np.sin(2 * math.pi * f * 2 * tt)
            pad += 0.12 * np.sin(2 * math.pi * f * 3 * tt)
        pad *= env * 0.055
        s0 = int(start * SR)
        end = min(s0 + seg, n)
        mix[s0:end] += pad[:end - s0]
        # bass root, one octave down, soft
        root = chord[0] / 2
        mix[s0:end] += (0.10 * env[:end - s0]
                        * np.sin(2 * math.pi * root * tt[:end - s0]))
    # bell arpeggio: chord tones two octaves up, every 0.75 s
    bell_t = np.arange(0, DUR - 0.5, 0.75)
    for j, bt in enumerate(bell_t):
        chord = CHORDS[int(bt // SHOT_LEN)]
        f = chord[j % len(chord)] * 4
        s0 = int(bt * SR)
        seg = int(1.8 * SR)
        tt = np.arange(seg, dtype=np.float64) / SR
        bell = (np.sin(2 * math.pi * f * tt)
                + 0.4 * np.sin(2 * math.pi * f * 2 * tt)) \
            * np.exp(-tt * 2.2) * 0.11
        end = min(s0 + seg, n)
        mix[s0:end] += bell[:end - s0]
    # cosmic drone: low A with a slow tremolo
    mix += 0.05 * np.sin(2 * math.pi * 55.0 * t) \
        * (0.7 + 0.3 * np.sin(2 * math.pi * t / 12.0))
    # shimmer: high cluster, very quiet, trembling
    mix += 0.012 * np.sin(2 * math.pi * 1760.0 * t) \
        * (0.5 + 0.5 * np.sin(2 * math.pi * t / 3.0))
    # global fade in / out
    fade_in = np.minimum(1.0, t / 1.0)
    fade_out = np.minimum(1.0, (DUR - t) / 3.0)
    mix *= fade_in * fade_out
    peak = np.max(np.abs(mix))
    mix = (mix / peak * 0.85) if peak > 0 else mix
    pcm = np.clip(mix, -1, 1)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    data = (stereo * 32767).astype(np.int16).tobytes()
    with wave.open(AUDIO_PATH, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(data)


# ------------------------------------------------------------------- main
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("synthesising audio ...")
    synth_audio()
    print("building shots ...")
    shots = [fn() for fn in SHOTS_BUILDERS]
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
           "-i", AUDIO_PATH,
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-preset", "medium", "-crf", "26", "-threads", "1",
           "-c:a", "aac", "-b:a", "128k",
           "-metadata", "creation_time=2026-01-01T00:00:00Z",
           "-movflags", "+faststart",
           "-shortest", VIDEO_PATH]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fno in range(NFRAMES):
            shot = shots[fno // SHOT_FRAMES]
            t = (fno % SHOT_FRAMES) / SHOT_FRAMES
            proc.stdin.write(compose_frame(shot, t, fno))
            if (fno + 1) % 288 == 0:
                print(f"  frame {fno + 1}/{NFRAMES}")
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed with exit code {rc}")
    print(VIDEO_PATH)


if __name__ == "__main__":
    main()
