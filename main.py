#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — make.fun entry.

Renders one original cute dog portrait (a golden puppy) as a 640x640 PNG
to /output/entry.png. Pure Python 3.13 standard library only: a tiny PNG
encoder (zlib + struct) and a signed-distance-field vector drawing of the
puppy, sky, sun, clouds and grass. No network, no randomness — the same
bytes every run.
"""

import math
import os
import struct
import zlib

W = 640
H = 640


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (
        int(lerp(c1[0], c2[0], t) + 0.5),
        int(lerp(c1[1], c2[1], t) + 0.5),
        int(lerp(c1[2], c2[2], t) + 0.5),
    )


def over(dst, src, alpha):
    """Paint src colour over dst with coverage alpha (0..1)."""
    if alpha <= 0.0:
        return dst
    if alpha >= 1.0:
        return src
    return mix(dst, src, alpha)


def circle_cov(x, y, cx, cy, r, aa=1.6):
    """Coverage of a filled circle at pixel (x, y)."""
    dx = x - cx
    dy = y - cy
    d = math.sqrt(dx * dx + dy * dy) - r
    return clamp(0.5 - d / aa, 0.0, 1.0)


def ellipse_cov(x, y, cx, cy, rx, ry, aa=1.6):
    """Coverage of a filled axis-aligned ellipse at pixel (x, y)."""
    dx = (x - cx) / rx
    dy = (y - cy) / ry
    q = math.sqrt(dx * dx + dy * dy) - 1.0
    return clamp(0.5 - q * min(rx, ry) / aa, 0.0, 1.0)


def rot_ellipse_cov(x, y, cx, cy, rx, ry, ang, aa=1.6):
    """Coverage of a filled ellipse rotated by ang radians."""
    dx = x - cx
    dy = y - cy
    ca = math.cos(ang)
    sa = math.sin(ang)
    lx = dx * ca + dy * sa
    ly = -dx * sa + dy * ca
    q = math.sqrt((lx / rx) ** 2 + (ly / ry) ** 2) - 1.0
    return clamp(0.5 - q * min(rx, ry) / aa, 0.0, 1.0)


def render():
    # Palette.
    sky_top = (168, 216, 240)
    sky_bot = (255, 243, 214)
    sun_yellow = (255, 213, 92)
    cloud_white = (255, 255, 255)
    grass_top = (126, 196, 96)
    grass_bot = (82, 160, 72)
    fur = (242, 192, 99)
    fur_dark = (181, 126, 46)
    fur_light = (253, 235, 200)
    cream = (253, 235, 200)
    dark = (58, 36, 21)
    nose_col = (46, 27, 18)
    pink = (242, 139, 160)
    blush = (245, 163, 163)
    red = (214, 69, 69)
    white = (255, 255, 255)

    buf = bytearray(W * H * 3)

    for y in range(H):
        # Sky gradient, cheap: only depends on y.
        t = y / (H - 1)
        sky = mix(sky_top, sky_bot, t)
        for x in range(W):
            px = sky
            # --- Sun with a soft glow, top-left. ---
            if 20 <= x <= 210 and 10 <= y <= 200:
                glow = circle_cov(x, y, 110, 100, 74, aa=26.0)
                px = over(px, (255, 230, 150), glow * 0.55)
                px = over(px, sun_yellow, circle_cov(x, y, 110, 100, 48))
            # --- Clouds. ---
            if 380 <= x <= 600 and 60 <= y <= 160:
                c = 0.0
                c = max(c, ellipse_cov(x, y, 470, 115, 80, 26))
                c = max(c, ellipse_cov(x, y, 520, 96, 55, 22))
                c = max(c, ellipse_cov(x, y, 420, 98, 48, 20))
                px = over(px, cloud_white, c * 0.95)
            if 60 <= x <= 260 and 150 <= y <= 240:
                c = 0.0
                c = max(c, ellipse_cov(x, y, 150, 200, 70, 22))
                c = max(c, ellipse_cov(x, y, 195, 186, 45, 18))
                px = over(px, cloud_white, c * 0.92)
            # --- Grass band along the bottom. ---
            edge = 520 + 8.0 * math.sin(x * 0.02)
            if y >= edge - 2:
                gt = clamp((y - 520) / 120.0, 0.0, 1.0)
                gc = mix(grass_top, grass_bot, gt)
                cov = clamp((y - (edge - 2)) / 2.0, 0.0, 1.0)
                px = over(px, gc, cov)
                # Grass blades.
                for bx, bh in ((80, 26), (150, 20), (560, 24), (610, 18)):
                    if abs(x - bx) <= 2 and edge <= y <= edge + bh:
                        px = over(px, (70, 140, 60), 0.9)
            # --- Flowers on the grass. ---
            for fx, fy, pc in ((95, 585, (255, 120, 150)), (545, 600, (255, 255, 255)),
                               (600, 570, (255, 190, 90))):
                if abs(x - fx) <= 14 and fy - 22 <= y <= fy + 4:
                    if abs(x - fx) <= 2 and fy - 18 <= y <= fy:
                        px = over(px, (70, 140, 60), 0.9)
                    for ox, oy in ((-8, -8), (8, -8), (0, -12), (-8, 2), (8, 2)):
                        px = over(px, pc, circle_cov(x, y, fx + ox, fy + oy, 6))
                    px = over(px, (255, 200, 40), circle_cov(x, y, fx, fy - 5, 5))
            # --- Puppy body / shoulders. ---
            if 110 <= x <= 530 and 470 <= y <= 640:
                px = over(px, fur, ellipse_cov(x, y, 320, 660, 215, 165))
                # Belly patch.
                px = over(px, cream, ellipse_cov(x, y, 320, 640, 120, 80))
            # --- Red bandana at the neck. ---
            if 190 <= x <= 450 and 500 <= y <= 640:
                # Triangle pointing down.
                in_tri = (y >= 505 and y <= 620
                          and x >= 320 - (y - 505) * 0.95
                          and x <= 320 + (y - 505) * 0.95)
                if in_tri:
                    px = over(px, red, 1.0)
                    # Polka dots on the bandana.
                    for dx_, dy_ in ((-40, 30), (40, 30), (0, 55), (-20, 70), (20, 70)):
                        px = over(px, white, circle_cov(x, y, 320 + dx_, 505 + dy_, 5))
                px = over(px, red, circle_cov(x, y, 320, 512, 16))
            # --- Floppy ears (behind the head). ---
            if 100 <= x <= 260 and 170 <= y <= 430:
                px = over(px, fur_dark, rot_ellipse_cov(x, y, 178, 300, 52, 112, 0.42))
                px = over(px, (217, 154, 69), rot_ellipse_cov(x, y, 190, 305, 34, 88, 0.42))
            if 380 <= x <= 540 and 170 <= y <= 430:
                px = over(px, fur_dark, rot_ellipse_cov(x, y, 462, 300, 52, 112, -0.42))
                px = over(px, (217, 154, 69), rot_ellipse_cov(x, y, 450, 305, 34, 88, -0.42))
            # --- Head. ---
            if 150 <= x <= 490 and 140 <= y <= 500:
                head = circle_cov(x, y, 320, 320, 165)
                px = over(px, fur, head)
                # Forehead tuft.
                px = over(px, fur, circle_cov(x, y, 288, 162, 22))
                px = over(px, fur, circle_cov(x, y, 320, 150, 24))
                px = over(px, fur, circle_cov(x, y, 352, 162, 22))
                # Light patch on the forehead.
                px = over(px, cream, ellipse_cov(x, y, 320, 215, 58, 42))
                # Blush cheeks.
                px = over(px, blush, circle_cov(x, y, 205, 388, 22) * 0.75)
                px = over(px, blush, circle_cov(x, y, 435, 388, 22) * 0.75)
                # Muzzle.
                px = over(px, cream, ellipse_cov(x, y, 320, 398, 105, 72))
                # Eyebrows.
                px = over(px, fur_dark, rot_ellipse_cov(x, y, 250, 258, 26, 9, -0.12))
                px = over(px, fur_dark, rot_ellipse_cov(x, y, 390, 258, 26, 9, 0.12))
                # Eyes: dark with a bright sparkle.
                for ex in (250, 390):
                    px = over(px, dark, circle_cov(x, y, ex, 300, 26))
                    px = over(px, white, circle_cov(x, y, ex - 8, 291, 8))
                    px = over(px, white, circle_cov(x, y, ex + 8, 308, 3.5))
                # Nose.
                px = over(px, nose_col, ellipse_cov(x, y, 320, 372, 32, 22))
                px = over(px, (120, 90, 80), circle_cov(x, y, 312, 366, 5))
                # Philtrum line from nose to mouth.
                if 316 <= x <= 324 and 390 <= y <= 412:
                    px = over(px, nose_col, 0.9)
                # Smile: arc of a circle below the nose.
                dx = x - 320
                dy = y - 388
                dist = math.sqrt(dx * dx + dy * dy)
                if 380 <= y <= 440 and abs(dist - 42) <= 3.5 and dy > 0:
                    px = over(px, nose_col, 0.9)
                # Tongue sticking out.
                px = over(px, pink, ellipse_cov(x, y, 320, 448, 34, 30))
                px = over(px, (210, 100, 125), ellipse_cov(x, y, 320, 448, 8, 22))
                # Freckles on the muzzle.
                for fx_, fy_ in ((268, 400), (282, 416), (372, 400), (358, 416)):
                    px = over(px, (160, 110, 70), circle_cov(x, y, fx_, fy_, 2.5))
            i = (y * W + x) * 3
            buf[i] = px[0]
            buf[i + 1] = px[1]
            buf[i + 2] = px[2]
    return bytes(buf)


def png_bytes(rgb, width, height):
    """Encode raw RGB bytes as a PNG (filter 0 on every scanline)."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", comp)
        + chunk(b"IEND", b"")
    )


def main() -> None:
    rgb = render()
    data = png_bytes(rgb, W, H)
    assert len(data) <= 1048576, f"PNG is {len(data)} bytes, gate is 1 MiB"
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
