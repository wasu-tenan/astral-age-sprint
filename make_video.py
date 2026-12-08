#!/usr/bin/env python3
"""Astral Age — One Minute of Star Magic.

Renders the 48 s vertical pilot (1080x1920, 24 fps) entirely from code:
procedural nebula skies, chrome geometry, glowing sigils and a hooded
traveller drawn the same way in every shot. Audio is synthesised with
numpy (detuned synth pads + arpeggio + shimmer), no samples, no stock.

Run:  python3 make_video.py   -> writes video.mp4 (+ audio.wav kept aside)
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

W, H = 1080, 1920
FPS = 24
SHOT_LEN = 6.0
N_SHOTS = 8
DUR = SHOT_LEN * N_SHOTS  # 48 s
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video.mp4")
AUDIO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio.wav")

rng = np.random.default_rng(20261207)


# ---------------------------------------------------------------- helpers
def hexcol(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def vgrad(w, h, top, mid, bot):
    """Vertical gradient top -> mid -> bot as a uint8 numpy array."""
    t = np.linspace(0, 1, h)[:, None, None]
    top = np.array(hexcol(top), float)
    mid = np.array(hexcol(mid), float)
    bot = np.array(hexcol(bot), float)
    upper = top[None, None, :] * (1 - t * 2) + mid[None, None, :] * (t * 2)
    lower = mid[None, None, :] * (1 - (t - 0.5) * 2) + bot[None, None, :] * ((t - 0.5) * 2)
    img = np.where(t < 0.5, upper, lower)
    return np.repeat(np.repeat(img, w, axis=1), 1, axis=0).astype(np.uint8)


def nebula(w, h, blobs, seed):
    """Soft coloured gas clouds: low-res gaussian blobs, upscaled smooth."""
    r = np.random.default_rng(seed)
    sw, sh = w // 8, h // 8
    ys, xs = np.mgrid[0:sh, 0:sw].astype(float)
    acc = np.zeros((sh, sw, 3), float)
    for (cx, cy, rad, col, amp) in blobs:
        g = np.exp(-(((xs - cx * sw) ** 2 + (ys - cy * sh) ** 2) / (2 * (rad * sw) ** 2)))
        acc += g[:, :, None] * np.array(hexcol(col), float)[None, None, :] * amp
    acc = np.clip(acc, 0, 255)
    img = Image.fromarray(acc.astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img).astype(float)


def add_stars(img, n, seed, ymax=1.0, bright=1.0):
    r = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    for _ in range(n):
        x = r.uniform(0, w)
        y = r.uniform(0, h * ymax)
        s = r.uniform(0.6, 2.4) * bright
        a = int(r.uniform(90, 255))
        tint = tuple(int(v) for v in r.choice([(255, 255, 255), (200, 220, 255), (255, 220, 240), (255, 240, 200)]))
        d.ellipse([x - s, y - s, x + s, y + s], fill=tint + (a,))
        if r.random() < 0.06:  # cross flare on a few bright stars
            L = s * 5
            d.line([x - L, y, x + L, y], fill=tint + (a // 2,), width=1)
            d.line([x, y - L, x, y + L], fill=tint + (a // 2,), width=1)
    return img


def radial_glow(size, col, inner=255, outer=0):
    """RGBA radial glow sprite."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s].astype(float)
    dist = np.sqrt((xx - s / 2) ** 2 + (yy - s / 2) ** 2) / (s / 2)
    a = np.clip(1 - dist, 0, 1) ** 2 * (inner - outer) + outer
    arr = np.zeros((s, s, 4), np.uint8)
    arr[:, :, 0:3] = hexcol(col)
    arr[:, :, 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def chrome_bar(d, x0, y0, x1, y1, base=(150, 170, 205)):
    """A chrome slab: vertical bands + bright edge."""
    w = x1 - x0
    bands = [(200, 215, 240), (90, 105, 140), (170, 185, 220), (60, 72, 105),
             (210, 225, 245), (120, 135, 170)]
    bx = x0
    i = 0
    while bx < x1:
        bw = max(6, w // 14)
        c = bands[i % len(bands)]
        d.rectangle([bx, y0, min(bx + bw, x1), y1], fill=c)
        bx += bw
        i += 1
    d.line([x0, y0, x0, y1], fill=(235, 245, 255), width=4)
    d.line([x1, y0, x1, y1], fill=(40, 48, 70), width=3)


def draw_sigil(size, col, col2):
    """Glowing sigil: concentric circles, triangle, spokes, rune ticks."""
    col = hexcol(col)
    col2 = hexcol(col2)
    s = size
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    r = s * 0.46
    lw = max(3, s // 90)
    d.ellipse([c - r, c - r, c + r, c + r], outline=col + (255,), width=lw)
    d.ellipse([c - r * 0.78, c - r * 0.78, c + r * 0.78, c + r * 0.78],
              outline=col2 + (220,), width=max(2, lw - 1))
    for k in range(3):  # triangle
        a0 = -math.pi / 2 + k * 2 * math.pi / 3
        a1 = -math.pi / 2 + (k + 1) * 2 * math.pi / 3
        d.line([c + r * 0.8 * math.cos(a0), c + r * 0.8 * math.sin(a0),
                c + r * 0.8 * math.cos(a1), c + r * 0.8 * math.sin(a1)],
               fill=col + (255,), width=lw)
    for k in range(12):  # spokes + rune ticks
        a = k * math.pi / 6
        d.line([c + r * 0.8 * math.cos(a), c + r * 0.8 * math.sin(a),
                c + r * 0.98 * math.cos(a), c + r * 0.98 * math.sin(a)],
               fill=col2 + (200,), width=max(2, lw - 1))
    d.ellipse([c - r * 0.12, c - r * 0.12, c + r * 0.12, c + r * 0.12],
              outline=col + (255,), width=lw)
    d.ellipse([c - r * 0.05, c - r * 0.05, c + r * 0.05, c + r * 0.05],
              fill=col + (255,))
    return im


def draw_traveller(h, rim, staff=False, orb=False):
    """The hooded traveller, drawn the same way in every shot.

    Returns an RGBA sprite (w ~ 0.62*h). Dark violet cloak, pointed hood,
    shadowed face with two glowing eyes, rim light on the cloak edge.
    """
    rim = hexcol(rim)
    w = int(h * 0.62)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w / 2
    # --- glow layer: cloak + hood shapes in rim colour, blurred
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.polygon([(cx - w * 0.16, h * 0.30), (cx + w * 0.16, h * 0.30),
               (cx + w * 0.42, h * 0.98), (cx - w * 0.42, h * 0.98)], fill=rim + (255,))
    g.ellipse([cx - w * 0.17, h * 0.02, cx + w * 0.17, h * 0.26], fill=rim + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(max(6, h // 60)))
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    # --- cloak
    d.polygon([(cx - w * 0.16, h * 0.30), (cx + w * 0.16, h * 0.30),
               (cx + w * 0.44, h * 0.99), (cx - w * 0.44, h * 0.99)],
              fill=(14, 9, 28, 255))
    # cloak folds
    d.line([cx - w * 0.05, h * 0.42, cx - w * 0.12, h * 0.97], fill=(30, 20, 52, 255), width=max(2, h // 160))
    d.line([cx + w * 0.06, h * 0.42, cx + w * 0.14, h * 0.97], fill=(30, 20, 52, 255), width=max(2, h // 160))
    # sash
    d.polygon([(cx - w * 0.20, h * 0.56), (cx + w * 0.20, h * 0.56),
               (cx + w * 0.24, h * 0.62), (cx - w * 0.24, h * 0.62)], fill=rim + (230,))
    # --- hood: pointed cap + face shadow
    d.polygon([(cx - w * 0.20, h * 0.16), (cx, -h * 0.02), (cx + w * 0.20, h * 0.16)],
              fill=(18, 11, 34, 255))
    d.ellipse([cx - w * 0.185, h * 0.045, cx + w * 0.185, h * 0.27], fill=(18, 11, 34, 255))
    d.ellipse([cx - w * 0.115, h * 0.10, cx + w * 0.115, h * 0.235], fill=(4, 2, 10, 255))
    # glowing eyes
    er = max(2, h // 130)
    d.ellipse([cx - w * 0.055 - er, h * 0.155 - er, cx - w * 0.055 + er, h * 0.155 + er],
              fill=(150, 240, 255, 255))
    d.ellipse([cx + w * 0.055 - er, h * 0.155 - er, cx + w * 0.055 + er, h * 0.155 + er],
              fill=(150, 240, 255, 255))
    # rim light on cloak + hood edges
    d.line([cx - w * 0.16, h * 0.30, cx - w * 0.44, h * 0.99], fill=rim + (255,), width=max(3, h // 120))
    d.arc([cx - w * 0.185, h * 0.045, cx + w * 0.185, h * 0.27], 150, 330, fill=rim + (255,), width=max(3, h // 120))
    if staff:
        sx = cx + w * 0.52
        d.line([sx, h * 0.18, sx + w * 0.06, h * 0.99], fill=(200, 160, 90, 255), width=max(6, h // 90))
        d.ellipse([sx - w * 0.06, h * 0.08, sx + w * 0.12, h * 0.20], fill=(255, 220, 140, 255))
    if orb:
        pass  # orb glow is pasted separately by the shot
    return im


def ridge(d, w, h, ybase, amp, col, seed):
    r = np.random.default_rng(seed)
    pts = [(0, h)]
    xs = np.linspace(0, w, 24)
    ys = ybase + np.cumsum(r.uniform(-amp, amp, 24))
    ys = np.clip(ys, ybase - amp * 2, ybase + amp * 2)
    pts += list(zip(xs, ys)) + [(w, h)]
    d.polygon(pts, fill=col)


# ---------------------------------------------------------------- shot backgrounds
# Each returns an oversized (W+120, H+120) PIL image; per-frame we crop a
# slowly moving window and resize to W,H (slow pan/zoom).
OW, OH = W + 120, H + 120


def shot_bg(idx):
    if idx == 0:  # traveller under a violet nebula, big moon
        base = vgrad(OW, OH, "#1a0b2e", "#4b1d6b", "#12041f")
        nb = nebula(OW, OH, [(0.25, 0.22, 0.30, "#c44fd8", 0.9),
                              (0.75, 0.35, 0.34, "#5a4fd8", 0.8),
                              (0.55, 0.12, 0.22, "#ff7ad9", 0.7),
                              (0.15, 0.55, 0.28, "#3fd2ff", 0.5)], seed=11)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([OW * 0.68, OH * 0.06, OW * 0.92, OH * 0.19], fill=(235, 220, 255, 255))
        d.ellipse([OW * 0.70, OH * 0.075, OW * 0.90, OH * 0.175], fill=(210, 190, 245, 255))
        ridge(d, OW, OH, OH * 0.86, 26, (10, 4, 20, 255), seed=21)
        ridge(d, OW, OH, OH * 0.93, 18, (6, 2, 14, 255), seed=22)
        return add_stars(img, 420, seed=31, ymax=0.8)
    if idx == 1:  # chrome monoliths + sigil gate
        base = vgrad(OW, OH, "#06122e", "#123a5c", "#04060f")
        nb = nebula(OW, OH, [(0.5, 0.25, 0.35, "#2f7fd8", 0.8),
                              (0.2, 0.5, 0.25, "#7a4fd8", 0.5)], seed=12)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
        chrome_bar(d, OW * 0.16, OH * 0.30, OW * 0.30, OH * 0.92)
        chrome_bar(d, OW * 0.70, OH * 0.30, OW * 0.84, OH * 0.92)
        d.rectangle([OW * 0.30, OH * 0.86, OW * 0.70, OH * 0.92], fill=(40, 48, 70))
        ridge(d, OW, OH, OH * 0.92, 14, (5, 4, 12), seed=23)
        return add_stars(img, 380, seed=32, ymax=0.75)
    if idx == 2:  # crystal field
        base = vgrad(OW, OH, "#2b0a3d", "#7a1e5e", "#160422")
        nb = nebula(OW, OH, [(0.3, 0.2, 0.3, "#ff5fb0", 0.7),
                              (0.8, 0.3, 0.3, "#6f5fd8", 0.7)], seed=13)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        r = np.random.default_rng(41)
        for _ in range(9):  # background crystals
            x = r.uniform(0, OW)
            bw = r.uniform(50, 130)
            bh = r.uniform(180, 420)
            yb = OH * r.uniform(0.78, 0.9)
            col = (110, 220, 255) if r.random() < 0.5 else (255, 120, 210)
            d.polygon([(x, yb - bh), (x + bw / 2, yb), (x - bw / 2, yb)], fill=col + (170,))
            d.line([x, yb - bh, x + bw / 2, yb], fill=(255, 255, 255, 200), width=3)
        ridge(d, OW, OH, OH * 0.88, 20, (12, 3, 22, 255), seed=24)
        for _ in range(5):  # foreground crystals
            x = r.uniform(0, OW)
            bw = r.uniform(90, 190)
            bh = r.uniform(260, 520)
            yb = OH * r.uniform(0.92, 1.0)
            col = (255, 130, 215) if r.random() < 0.5 else (120, 230, 255)
            d.polygon([(x, yb - bh), (x + bw / 2, yb), (x - bw / 2, yb)], fill=col + (235,))
            d.line([x, yb - bh, x + bw / 2, yb], fill=(255, 255, 255, 230), width=4)
        return add_stars(img, 360, seed=33, ymax=0.7)
    if idx == 3:  # sigil ignites / spell
        base = vgrad(OW, OH, "#0b1030", "#3d1a6e", "#0a0218")
        nb = nebula(OW, OH, [(0.5, 0.4, 0.4, "#8a4fd8", 0.9),
                              (0.2, 0.15, 0.25, "#ffd76a", 0.4)], seed=14)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        ridge(d, OW, OH, OH * 0.88, 22, (8, 3, 18, 255), seed=25)
        ridge(d, OW, OH, OH * 0.94, 16, (5, 2, 12, 255), seed=26)
        return add_stars(img, 400, seed=34, ymax=0.8)
    if idx == 4:  # chrome city / star temple
        base = vgrad(OW, OH, "#0a1030", "#1c2a55", "#05060f")
        nb = nebula(OW, OH, [(0.5, 0.18, 0.35, "#4f7fd8", 0.7),
                              (0.85, 0.4, 0.25, "#d84fb0", 0.5)], seed=15)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
        r = np.random.default_rng(51)
        for k in range(11):  # towers
            x0 = k * OW / 11 + r.uniform(-8, 8)
            tw = OW / 11 * r.uniform(0.55, 0.85)
            th = OH * r.uniform(0.28, 0.62)
            chrome_bar(d, x0, OH * 0.88 - th, x0 + tw, OH * 0.88)
            if r.random() < 0.6:  # neon window strip
                d.rectangle([x0 + 4, OH * 0.88 - th * 0.7, x0 + tw - 4, OH * 0.88 - th * 0.7 + 5],
                            fill=(255, 90, 200) if r.random() < 0.5 else (90, 220, 255))
        # temple dome centre: darker chrome dome with a glowing ring + spire
        d.ellipse([OW * 0.40, OH * 0.62, OW * 0.60, OH * 0.88], fill=(120, 130, 170))
        d.ellipse([OW * 0.40, OH * 0.62, OW * 0.60, OH * 0.88], outline=(90, 200, 255), width=4)
        d.polygon([(OW * 0.485, OH * 0.62), (OW * 0.515, OH * 0.62), (OW * 0.50, OH * 0.54)],
                  fill=(150, 165, 200))
        d.ellipse([OW * 0.485, OH * 0.52, OW * 0.515, OH * 0.54], fill=(255, 220, 140))
        d.rectangle([OW * 0.40, OH * 0.76, OW * 0.60, OH * 0.88], fill=(110, 120, 155))
        ridge(d, OW, OH, OH * 0.95, 12, (4, 3, 10), seed=27)
        return add_stars(img, 380, seed=35, ymax=0.6)
    if idx == 5:  # traveller with the glowing orb
        base = vgrad(OW, OH, "#050a24", "#12224d", "#02040c")
        nb = nebula(OW, OH, [(0.7, 0.25, 0.3, "#3f6fd8", 0.7),
                              (0.25, 0.45, 0.28, "#7a4fd8", 0.6)], seed=16)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        ridge(d, OW, OH, OH * 0.90, 20, (6, 4, 16, 255), seed=28)
        return add_stars(img, 460, seed=36, ymax=0.85)
    if idx == 6:  # nebula storm / ascent
        base = vgrad(OW, OH, "#2a0a4d", "#6b1e7a", "#12042a")
        nb = nebula(OW, OH, [(0.3, 0.3, 0.38, "#ff5fb0", 0.9),
                              (0.75, 0.55, 0.36, "#5a3fd8", 0.9),
                              (0.55, 0.15, 0.25, "#ffd76a", 0.5),
                              (0.15, 0.75, 0.3, "#3fd2ff", 0.6)], seed=17)
        img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        # light beam rising diagonally
        d.polygon([(OW * 0.42, OH), (OW * 0.52, OH), (OW * 0.62, 0), (OW * 0.52, 0)],
                  fill=(220, 190, 255, 60))
        d.polygon([(OW * 0.46, OH), (OW * 0.50, OH), (OW * 0.58, 0), (OW * 0.54, 0)],
                  fill=(240, 220, 255, 90))
        ridge(d, OW, OH, OH * 0.94, 18, (10, 3, 22, 255), seed=29)
        return add_stars(img, 420, seed=37, ymax=0.85)
    # idx == 7: dawn horizon, sigil above
    base = vgrad(OW, OH, "#2a1048", "#b3477a", "#1a0a2e")
    nb = nebula(OW, OH, [(0.5, 0.3, 0.35, "#ff8a5c", 0.7),
                          (0.2, 0.15, 0.25, "#8a4fd8", 0.6)], seed=18)
    img = Image.fromarray(np.clip(base.astype(float) + nb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([OW * 0.38, OH * 0.52, OW * 0.62, OH * 0.64], fill=(255, 214, 150, 255))
    d.ellipse([OW * 0.41, OH * 0.54, OW * 0.59, OH * 0.62], fill=(255, 236, 190, 255))
    ridge(d, OW, OH, OH * 0.78, 24, (26, 8, 34, 255), seed=30)
    ridge(d, OW, OH, OH * 0.88, 18, (14, 4, 22, 255), seed=31)
    return add_stars(img, 300, seed=38, ymax=0.55)


# ---------------------------------------------------------------- per-shot staging
# (traveller height px, x fraction, feet y fraction, rim colour, staff?)
STAGE = [
    (1050, 0.50, 0.97, "#b46dff", False),   # 0 big traveller, violet nebula
    (520, 0.50, 0.93, "#6fd2ff", False),    # 1 small traveller at the gate
    (620, 0.55, 0.90, "#ff7ad9", False),    # 2 crossing the crystal field
    (950, 0.50, 0.96, "#ffd76a", True),     # 3 staff raised, sigil ignites
    (700, 0.50, 0.97, "#ff5fc8", False),    # 4 on the temple steps
    (1000, 0.50, 0.97, "#ffcf7a", False),   # 5 holding the orb
    (700, 0.52, 0.86, "#c99aff", False),    # 6 ascending the beam
    (900, 0.58, 0.97, "#ffb46a", False),    # 7 at the dawn horizon
]


def render_frame(shot, t, bg, trav, sigil, orb_glow):
    """t in [0,1] within the shot."""
    # slow pan + gentle zoom: crop window drifts and shrinks slightly
    cw = OW - int(40 * t)
    ch = OH - int(40 * t)
    ox = int(20 + 60 * math.sin(t * math.pi))  # drift right then back
    oy = int(10 + 40 * t)
    frame = bg.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR)

    if shot == 1:  # sigil gate between the monoliths
        s = sigil.rotate(8 * math.sin(t * math.pi * 2), resample=Image.BICUBIC,
                         center=(sigil.width / 2, sigil.height / 2))
        frame.alpha_composite(s, (int(W * 0.5 - s.width / 2), int(H * 0.30 - s.height / 2)))
    if shot == 3:  # big sigil igniting behind the traveller
        sc = 1.0 + 0.12 * math.sin(t * math.pi)
        s = sigil.resize((int(sigil.width * sc), int(sigil.height * sc)), Image.BICUBIC)
        s = s.rotate(20 * t, resample=Image.BICUBIC, center=(s.width / 2, s.height / 2))
        frame.alpha_composite(s, (int(W * 0.5 - s.width / 2), int(H * 0.34 - s.height / 2)))
        glow = radial_glow(700, "#ffd76a")
        frame.alpha_composite(glow, (int(W / 2 - 350), int(H * 0.34 - 350)))
    if shot == 5:  # orb glow pulsing behind the traveller's hands
        sc = 1.0 + 0.10 * math.sin(t * math.pi * 2)
        g = orb_glow.resize((int(orb_glow.width * sc), int(orb_glow.height * sc)), Image.BICUBIC)
        frame.alpha_composite(g, (int(W * 0.5 - g.width / 2), int(H * 0.52 - g.height / 2)))
    if shot == 6:  # ascent: traveller rises along the beam
        pass  # handled by bob below (negative drift)
    if shot == 7:  # sigil above the dawn sun
        s = sigil.resize((int(sigil.width * 0.62), int(sigil.height * 0.62)), Image.BICUBIC)
        frame.alpha_composite(s, (int(W * 0.5 - s.width / 2), int(H * 0.16 - s.height / 2)))

    # traveller with a gentle bob (rise in shot 6, drift in shot 2)
    th, txf, tyf, rim, staff = STAGE[shot]
    bob = 12 * math.sin(t * math.pi * 2)
    if shot == 6:
        bob = -260 * t
    if shot == 2:
        txf = 0.42 + 0.26 * t  # walks across the crystal field
    x = int(W * txf - trav.width / 2)
    y = int(H * tyf - trav.height + bob)
    frame.alpha_composite(trav, (x, y))
    if shot == 5:  # the glowing orb, held out to the traveller's side
        ox = int(W * txf + trav.width * 0.42)
        oy = int(H * tyf - trav.height * 0.42 + bob)
        og = radial_glow(260, "#ffcf7a")
        frame.alpha_composite(og, (ox - 130, oy - 130))
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([ox - 34, oy - 34, ox + 34, oy + 34], fill=(255, 226, 160, 255))
        d.ellipse([ox - 20, oy - 20, ox + 20, oy + 20], fill=(255, 244, 210, 255))
    return frame.convert("RGB")


# ---------------------------------------------------------------- audio
def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def synth_audio():
    sr = 44100
    n = int(DUR * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)

    # pad chords: Am9 - Fmaj7 - Cmaj7 - G6, 12 s each
    chords = [[57, 64, 67, 71, 76], [53, 57, 60, 64, 69],
              [48, 55, 59, 62, 64], [55, 59, 62, 66, 71]]
    for ci, chord in enumerate(chords):
        s0, s1 = int(ci * 12 * sr), int(min((ci + 1) * 12, DUR) * sr)
        seg = np.zeros(s1 - s0)
        tt = np.arange(s1 - s0) / sr
        for m in chord:
            f = midi(m)
            for det in (-0.998, 1.0, 1.003):  # detuned saws
                ph = 2 * np.pi * f * det * tt
                saw = np.zeros_like(tt)
                for k in range(1, 9):
                    saw += np.sin(k * ph) / k
                seg += saw / 3
        # moving-average lowpass (vectorised): warms the detuned saws
        win = 600
        lp = np.convolve(seg, np.ones(win) / win, mode="same")
        env = np.minimum(1, tt / 2.5) * np.minimum(1, (12 - tt) / 3.0)
        out[s0:s1] += lp * env * 0.16

    # gentle arpeggio, pentatonic, every 0.5 s
    scale = [69, 72, 74, 76, 79, 81, 84, 88]
    r = np.random.default_rng(7)
    note_i = 0
    for start in np.arange(1.0, DUR - 1, 0.5):
        m = scale[r.integers(0, len(scale))]
        f = midi(m)
        s0 = int(start * sr)
        L = min(int(1.6 * sr), n - s0)
        tt = np.arange(L) / sr
        tone = np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2 * tt)
        tone *= np.exp(-2.2 * tt)
        out[s0:s0 + L] += tone * 0.10
        note_i += 1

    # shimmer: high sines with slow LFO
    for f0 in (1567.98, 2093.0, 2637.0):
        out += 0.02 * np.sin(2 * np.pi * f0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t))

    # simple echo taps (reverb-ish)
    for delay, gain in ((0.28, 0.25), (0.56, 0.12)):
        d = int(delay * sr)
        out[d:] += out[:-d] * gain

    out /= np.max(np.abs(out)) * 1.15  # peak ~ -1.2 dB
    pcm = (out * 32767).astype(np.int16)
    with wave.open(AUDIO, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio:", AUDIO, os.path.getsize(AUDIO), "bytes")


# ---------------------------------------------------------------- main
def main():
    orb_glow = radial_glow(620, "#ffcf7a")
    synth_audio()

    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "pipe:0", "-i", AUDIO,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-shortest", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = 0
    for shot in range(N_SHOTS):
        bg = shot_bg(shot).convert("RGBA")
        th, txf, tyf, rim, staff = STAGE[shot]
        trav = draw_traveller(th, rim, staff=staff)
        sigil = draw_sigil(760, "#ffd76a", "#6ff2ff") if shot in (1, 3, 7) else None
        for f in range(int(SHOT_LEN * FPS)):
            t = f / (SHOT_LEN * FPS)
            frame = render_frame(shot, t, bg, trav, sigil, orb_glow)
            proc.stdin.write(frame.tobytes())
            total += 1
        print(f"shot {shot + 1}/8 done ({total} frames)", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed rc={rc}")
    print("video:", OUT, os.path.getsize(OUT), "bytes, frames:", total)


if __name__ == "__main__":
    main()
