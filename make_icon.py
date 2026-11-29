# -*- coding: utf-8 -*-
"""生成 CuteClock 的 .ico 图标（纯标准库，超采样抗锯齿）。"""
import colorsys
import math
import os
import struct


def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
    return r, g, b


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    cx, cy = x1 + t * dx, y1 + t * dy
    return math.hypot(px - cx, py - cy)


def sample(px, py, size):
    """返回 (r,g,b,a) 0-255。"""
    c = (size - 1) / 2.0
    R = size * 0.455
    dx, dy = px - c, py - c
    d = math.hypot(dx, dy)
    if d > R:
        return 0, 0, 0, 0
    ang = (math.atan2(dy, dx) / (2 * math.pi) + 0.5) % 1.0
    hue = 320 + ang * 90
    r, g, b = hsv(hue, 0.85 - 0.45 * (d / R) ** 2, 1.0)
    # 外描边
    if d > R - size * 0.075:
        r, g, b = hsv(hue + 10, 0.80, 0.30)
    else:
        # 指针：10 点 / 2 点方向
        w = size * 0.075
        lw = size * 0.30
        a1 = math.radians(-140)
        a2 = math.radians(-25)
        if (seg_dist(px, py, c, c, c + math.cos(a1) * lw, c + math.sin(a1) * lw) < w or
                seg_dist(px, py, c, c, c + math.cos(a2) * lw, c + math.sin(a2) * lw) < w):
            r, g, b = 1.0, 1.0, 1.0
        elif d < size * 0.055:
            r, g, b = 1.0, 0.96, 0.72
    return int(r * 255), int(g * 255), int(b * 255), 255


def render(size, ss=3):
    rows = []
    for y in range(size - 1, -1, -1):
        row = bytearray()
        for x in range(size):
            rs = gs = bs = as_ = 0
            for sy in range(ss):
                for sx in range(ss):
                    r, g, b, a = sample(x + (sx + 0.5) / ss, y + (sy + 0.5) / ss, size)
                    rs += r * a
                    gs += g * a
                    bs += b * a
                    as_ += a
            n = ss * ss
            if as_ == 0:
                row += bytes((0, 0, 0, 0))
            else:
                row += bytes((int(bs / as_), int(gs / as_), int(rs / as_), int(as_ / n)))
        rows.append(bytes(row))
    pixels = b"".join(rows)
    # BITMAPINFOHEADER（高度写 2 倍）+ XOR 位图 + AND mask
    mask_stride = ((size + 31) // 32) * 4
    mask = b"\x00" * (mask_stride * size)
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                         len(pixels) + len(mask), 0, 0, 0, 0)
    return header + pixels + mask


def build(path, sizes=(64, 48, 32, 16)):
    images = [(s, render(s)) for s in sizes]
    out = bytearray()
    out += struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for s, data in images:
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for _, data in images:
        out += data
    with open(path, "wb") as fp:
        fp.write(out)
    return path


if __name__ == "__main__":
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    print(build(p), os.path.getsize(p))
