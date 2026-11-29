# -*- coding: utf-8 -*-
"""生成 CuteClock 的 .ico 图标（纯标准库，超采样抗锯齿）。"""
import colorsys
import math
import os
import struct


def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
    return r, g, b


def sample(px, py, size):
    """返回 (r,g,b,a) 0-255。画一颗番茄：果身 + 绿萼 + 果柄。"""
    s = float(size)
    # ---- 果身：超椭圆 ----
    bx, by = 0.500 * s, 0.580 * s
    rx, ry = 0.437 * s, 0.376 * s
    dx, dy = (px - bx) / rx, (py - by) / ry
    n = 2.35
    dn = (abs(dx) ** n + abs(dy) ** n) ** (1.0 / n)   # 1.0 = 边界

    # ---- 绿萼：7 瓣星形 ----
    cx, cy = 0.500 * s, 0.252 * s
    ex, ey = (px - cx) / s, (py - cy) / s
    er = math.hypot(ex, ey)
    eth = math.atan2(ey, ex)
    leaf_r = 0.172 * (0.42 + 0.58 * abs(math.cos(3.5 * (eth + 0.30))))
    in_leaf = er < leaf_r and ey < 0.052

    # ---- 果柄 ----
    in_stem = abs(px - 0.500 * s) < 0.030 * s and 0.042 * s < py < 0.250 * s

    if in_leaf or in_stem:
        # 绿色，靠边一圈描深绿
        edge = (er > leaf_r * 0.78) if in_leaf else (abs(px - 0.500 * s) > 0.019 * s or py < 0.062 * s)
        g = hsv(96, 0.62, 0.62) if edge else hsv(100, 0.55, 0.86)
        shade = 1.0 - 0.18 * max(0.0, (px - 0.5 * s) / s)
        r, gg, b = (min(1.0, c * shade) for c in g)
        return int(r * 255), int(gg * 255), int(b * 255), 255

    if dn < 1.0:
        if dn > 0.945:                        # 深红描边
            r, g, b = hsv(357, 0.92, 0.36)
        else:
            # 左亮右暗的球面渐变 + 上缘微亮
            k = max(0.0, min(1.0, (dx + 1.0) / 2.0))
            v = 1.0 - 0.32 * k
            v = min(1.0, v + 0.10 * max(0.0, -dy))
            r, g, b = hsv(2, 0.90, v)
        return int(r * 255), int(g * 255), int(b * 255), 255

    return 0, 0, 0, 0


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


def build(path, sizes=(256, 128, 64, 48, 32, 16)):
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
