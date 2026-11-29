# -*- coding: utf-8 -*-
"""
CuteClock —— 桌面卡通时钟（约 10cm x 5cm）

特性
- 一个大胖番茄当钟面：波浪状果形 + 纵向沟 + 顶部绿蒂，圆角外部透明，始终显示在其他程序之上
- 双击时钟弹出下拉框，可选 10 / 15 / 20 / 25 / 30 分钟
- 设定的时间到点后，窗口快速放大到两倍再缩回，连续三次（约 1.7 秒）
- 放大结束后时钟会留在最上层；想让它不挡工作，右键勾“置于最底层”即可沉回桌面
- 左键拖动移动位置（自动记忆）；右键菜单：立刻试一次 / 定时 / 取消定时 / 置于最底层 / 开机自启 / 退出

依赖：仅 Python 标准库（tkinter）
"""

import colorsys
import ctypes
import ctypes.wintypes
import datetime
import json
import math
import os
import sys
import time
import tkinter as tk
from tkinter import font as tkfont

# ---------------------------------------------------------------- 全局配置

KEY_COLOR = "#ff00fe"                  # 透明色键（圆角外部透明）
W_CM, H_CM = 10.0, 5.0                 # 时钟物理尺寸（厘米）
TIMER_OPTIONS = (10, 15, 20, 25, 30)   # 下拉框可选分钟数
PULSE_ZOOM = 2.0                       # 到点时的放大倍数
PULSE_TIMES = 3                        # 放大 → 缩回的反复次数
PULSE_PERIOD = 0.56                    # 一次放大 + 缩回的耗时（秒）

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "CuteClock")
CFG_PATH = os.path.join(APP_DIR, "config.json")
LOG_PATH = os.path.join(APP_DIR, "error.log")
STARTUP_DIR = os.path.join(os.environ.get("APPDATA", ""),
                           r"Microsoft\Windows\Start Menu\Programs\Startup")
STARTUP_FILE = os.path.join(STARTUP_DIR, "CuteClock.vbs")
WAKE_EVENT_NAME = "CuteClock_Wake_Event"   # 双击图标时用它把沉底的时钟唤回来

FONT_NUM = None
FONT_CN = None
DEBUG_LOG = bool(os.environ.get("CUTECLOCK_DEBUG"))


# ---------------------------------------------------------------- 小工具

def hsv(h, s, v):
    """HSV(0-360, 0-1, 0-1) -> #rrggbb"""
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def col_span(x, w, h, r):
    """圆角矩形内某一横坐标列的上下边界。"""
    if x < r:
        t = r - x
        d = math.sqrt(max(0.0, r * r - t * t))
        return r - d, h - r + d
    if x > w - r:
        t = x - (w - r)
        d = math.sqrt(max(0.0, r * r - t * t))
        return r - d, h - r + d
    return 0.0, h


def round_rect_flat(x1, y1, x2, y2, r, steps=7):
    """生成圆角矩形的扁平坐标序列（首点重复以闭合）。"""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts = []
    corners = (
        (x2 - r, y1 + r, -math.pi / 2),   # 右上
        (x2 - r, y2 - r, 0.0),            # 右下
        (x1 + r, y2 - r, math.pi / 2),    # 左下
        (x1 + r, y1 + r, math.pi),        # 左上
    )
    for cx, cy, a0 in corners:
        for i in range(steps + 1):
            a = a0 + (math.pi / 2) * i / steps
            pts.append(cx + r * math.cos(a))
            pts.append(cy + r * math.sin(a))
    pts.append(pts[0])
    pts.append(pts[1])
    return pts


def paint_bg(cv, w, h, r, hue0, hue_span, sat, v0, v1=None, ring=None, tags=()):
    """画彩虹渐变圆角背景（逐列填充，颜色随时间流动）。"""
    if v1 is None:
        v1 = v0
    base = hsv(hue0 + hue_span * 0.5, sat * 0.92, (v0 + v1) * 0.5)
    cv.create_polygon(round_rect_flat(0, 0, w, h, r), fill=base, outline="", tags=tags)
    x = 0.0
    while x < w - 0.5:
        step = 2.0 if (x < r - 4 or x > w - r + 4) else 8.0
        x2 = min(w, x + step)
        f = (x + step * 0.5) / w
        col = hsv(hue0 + hue_span * f, sat, v0 + (v1 - v0) * f)
        yt, yb = col_span(x + step * 0.5, w, h, r)
        cv.create_rectangle(x, yt, x2, yb, fill=col, outline="", tags=tags)
        x = x2
    if ring:
        cv.create_line(round_rect_flat(1.5, 1.5, w - 1.5, h - 1.5, r), fill=ring,
                       width=3, tags=tags)


# ---------------------------------------------------------------- 番茄造型

def tomato_geom(w, h):
    """番茄主体几何：中心 x/y、横向半径、纵向半径。"""
    return w * 0.5, h * 0.545, w * 0.405, h * 0.418


def tomato_pts(cx, cy, rx, ry, k=1.0, n=200, lobe=0.055, phase=0.30, sq=2.35):
    """番茄外形：超椭圆（两端圆润，不是橄榄尖）+ 5 条纵向浅沟 + 下半略丰满。"""
    e = 2.0 / sq
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        ct, st = math.cos(t), math.sin(t)
        px = math.copysign(abs(ct) ** e, ct)
        py = math.copysign(abs(st) ** e, st)
        f = 1.0 + lobe * math.cos(5 * t + phase)
        if st > 0.0:                       # 下半边更鼓一些
            f *= 1.0 + 0.035 * st
        elif st < -0.86:                   # 顶部中央的蒂窝
            py *= 1.0 - 0.055 * (abs(st) - 0.86) / 0.14
        pts.append(cx + rx * k * f * px)
        pts.append(cy + ry * k * f * py)
    pts.extend(pts[:2])
    return pts


def poly_spans(pts, x0, x1, k):
    """把闭合多边形按列切成 (ymin, ymax)，用于逐列填色（O(边数+列数)）。"""
    xs, ys = pts[0::2], pts[1::2]
    n = len(xs)
    dx = (x1 - x0) / float(k)
    spans = [[1e9, -1e9] for _ in range(k)]
    for i in range(n):
        ax, ay = xs[i], ys[i]
        bx, by = xs[(i + 1) % n], ys[(i + 1) % n]
        j0 = max(0, int((min(ax, bx) - x0) / dx))
        j1 = min(k - 1, int((max(ax, bx) - x0) / dx))
        for j in range(j0, j1 + 1):
            xc = x0 + (j + 0.5) * dx
            if ax == bx:
                if abs(xc - ax) > dx:
                    continue
                y = ay
            else:
                if not (min(ax, bx) <= xc <= max(ax, bx)):
                    continue
                y = ay + (by - ay) * (xc - ax) / (bx - ax)
            if y < spans[j][0]:
                spans[j][0] = y
            if y > spans[j][1]:
                spans[j][1] = y
    return spans


def blob_pts(cx, cy, rx, ry, n=7, k=1.0):
    """圆润的高光块。"""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        pts.append(cx + rx * k * math.cos(a))
        pts.append(cy + ry * k * math.sin(a))
    pts.extend(pts[:2])
    return pts


def crescent_pts(cx, cy, rx, ry, a0, a1, thick, steps=26):
    """贴着下缘的月牙形暗部。"""
    outer, inner = [], []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        outer += [cx + rx * math.cos(a), cy + ry * math.sin(a)]
        f = 1.0 - thick
        inner = [cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)] + inner
    return outer + inner


def sepal(cv, bx, by, ang_deg, length, width, fill, outline, lw=3, curl=10.0, tags=()):
    """一片萼片：从果柄根部向外张开、末端微微下弯的尖叶。"""
    a0 = math.radians(ang_deg)
    a1 = math.radians(ang_deg + curl)
    ca0, sa0 = math.cos(a0), math.sin(a0)
    ca1, sa1 = math.cos(a1), math.sin(a1)
    px, py = -sa0, ca0
    pts = [
        bx - px * width * 0.30, by - py * width * 0.30,                 # 根部
        bx + ca0 * length * 0.34 - px * width, by + sa0 * length * 0.34 - py * width,
        bx + ca1 * length * 0.78 - px * width * 0.42,
        by + sa1 * length * 0.78 - py * width * 0.42,
        bx + ca1 * length, by + sa1 * length,                            # 叶尖
        bx + ca1 * length * 0.78 + px * width * 0.42,
        by + sa1 * length * 0.78 + py * width * 0.42,
        bx + ca0 * length * 0.34 + px * width, by + sa0 * length * 0.34 + py * width,
        bx + px * width * 0.30, by + py * width * 0.30,
    ]
    pts.extend(pts[:2])
    cv.create_polygon(pts, fill=fill, outline=outline, width=lw,
                      smooth=True, tags=tags)


def paint_tomato(cv, w, h, tags=()):
    """画一个胖番茄当钟面底板：波浪外形 + 立体果肉 + 顶部绿蒂。"""
    cx, cy, rx, ry = tomato_geom(w, h)
    rim = hsv(357, 0.90, 0.42)

    # 1) 外缘（深红兜底，自然形成描边）
    cv.create_polygon(tomato_pts(cx, cy, rx, ry), fill=rim, outline="", tags=tags)

    # 2) 果肉：逐列横向渐变，左亮右暗做出球感
    inner = tomato_pts(cx, cy, rx * 0.986, ry * 0.986)
    x0, x1 = cx - rx * 1.04, cx + rx * 1.04
    k = 150
    dx = (x1 - x0) / k
    for j, (ya, yb) in enumerate(poly_spans(inner, x0, x1, k)):
        if ya > yb:
            continue
        f = (x0 + j * dx - cx + rx) / (2.0 * rx)
        f = max(0.0, min(1.0, f))
        col = hsv(1 + 5 * f, 0.79 + 0.08 * f, 0.99 - 0.21 * f)
        cv.create_rectangle(x0 + j * dx, ya, x0 + (j + 1) * dx + 0.8, yb,
                            fill=col, outline="", tags=tags)
    # 内缘再收一道，盖住逐列填色的锯齿
    cv.create_line(tomato_pts(cx, cy, rx * 0.984, ry * 0.984), fill=rim,
                   width=max(2, int(h * 0.007)), tags=tags)

    # 3) 下缘暗部
    cv.create_polygon(crescent_pts(cx, cy, rx * 0.952, ry * 0.952, 20, 160, 0.105),
                      fill=hsv(356, 0.92, 0.62), outline="", tags=tags)

    # 4) 纵向浅沟：从蒂部向下发散，与外形起伏对齐
    rib = hsv(355, 0.92, 0.72)
    rw = max(2, int(h * 0.011))
    for a in (-65, -39, -13, 13, 39, 65):
        pts = []
        for i in range(14):
            s = i / 13.0
            ang = math.radians(90 + a * s)
            rad = 0.12 + 0.80 * s
            pts += [cx + rx * rad * math.cos(ang), cy + ry * rad * math.sin(ang)]
        cv.create_line(pts, fill=rib, width=rw, smooth=True, tags=tags)

    # 5) 高光：左上大光斑 + 一点高亮 + 肩部反光条
    arc = []
    for i in range(17):
        ang = math.radians(196 + 148 * i / 16.0)
        arc += [cx + rx * 0.855 * math.cos(ang), cy + ry * 0.855 * math.sin(ang)]
    cv.create_line(arc, fill=hsv(2, 0.45, 1.0), width=max(2, int(h * 0.013)),
                   smooth=True, capstyle="round", tags=tags)

    # 6) 果柄（先画，萼片压住根部）
    gx, gy = cx, cy - ry * 0.845
    stem = [gx, gy + h * 0.010, gx + w * 0.010, gy - h * 0.075,
            gx - w * 0.004, gy - h * 0.155]
    cv.create_line(stem, fill=hsv(96, 0.70, 0.30), width=int(h * 0.060),
                   smooth=True, capstyle="round", tags=tags)
    cv.create_line(stem, fill=hsv(88, 0.56, 0.66), width=int(h * 0.036),
                   smooth=True, capstyle="round", tags=tags)

    # 7) 萼片
    leaf, leaf_d = hsv(100, 0.58, 0.66), hsv(106, 0.74, 0.28)
    lw = max(2, int(h * 0.008))
    for ang, ln, curl in ((-4, 0.500, 15), (26, 0.445, 19), (56, 0.290, 24),
                          (88, 0.155, 6), (120, 0.290, -24), (154, 0.445, -19),
                          (184, 0.500, -15)):
        L = rx * ln
        sepal(cv, gx, gy, ang, L, L * 0.30, leaf, leaf_d, lw, curl, tags)
    cv.create_oval(gx - rx * 0.042, gy - ry * 0.050, gx + rx * 0.042, gy + ry * 0.050,
                   fill=hsv(94, 0.60, 0.46), outline=leaf_d,
                   width=max(2, lw), tags=tags)

def outline_text(cv, x, y, text, font, fill, outline, ow=3, anchor="center", tags=()):
    """带描边的文字（卡通风格）。"""
    for dx, dy in ((-ow, 0), (ow, 0), (0, -ow), (0, ow),
                   (-ow * 0.75, -ow * 0.75), (ow * 0.75, -ow * 0.75),
                   (-ow * 0.75, ow * 0.75), (ow * 0.75, ow * 0.75)):
        cv.create_text(x + dx, y + dy, text=text, font=font, fill=outline,
                       anchor=anchor, tags=tags)
    return cv.create_text(x, y, text=text, font=font, fill=fill, anchor=anchor, tags=tags)


# ---------------------------------------------------------------- 系统接口

def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_workarea():
    rect = ctypes.wintypes.RECT()
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
        if rect.right > rect.left and rect.bottom > rect.top:
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return 0, 0, 1920, 1080


# ---------------------------------------------------------------- 主程序

class CuteClock:
    def __init__(self, test_pulse=False, test_menu=False, test_timer=None, test_sink=None):
        enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title("CuteClock")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=KEY_COLOR)
        self.transparent_ok = True
        try:
            self.root.attributes("-transparentcolor", KEY_COLOR)
        except tk.TclError:
            self.transparent_ok = False
            self.root.configure(bg="#2b2140")

        self._pick_fonts()

        self.dpi = self._get_dpi()
        self.w = self._cm(W_CM)
        self.h = self._cm(H_CM)

        self.cfg = self._load_cfg()

        wa = get_workarea()
        x = self.cfg.get("x")
        y = self.cfg.get("y")
        if x is None or y is None:
            x = wa[2] - self.w - int(self._cm(1.2))
            y = wa[3] - self.h - int(self._cm(1.5))
        self.x, self.y = self._clamp(x, y, self.w, self.h)
        self.root.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
        self.bottom_mode = bool(self.cfg.get("bottom", False))

        self.canvas = tk.Canvas(self.root, bg=KEY_COLOR if self.transparent_ok else "#2b2140",
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        # 状态
        self.mode = "clock"            # clock | pulse
        self.target_ts = None          # 定时到点的时间戳
        self.timer_total = 0.0         # 定时总时长（秒）
        self._last_sec = -1
        self._last_tick = time.perf_counter()
        self._raise_cd = 0.0
        self._drag = None
        self._font_cache = {}

        # 脉冲（放大三次）
        self._pulse_t0 = 0.0
        self._pulse_cx = 0.0
        self._pulse_cy = 0.0

        # 下拉框
        self._menu_win = None
        self._menu_cv = None
        self._menu_rows = []
        self._menu_hover = -1
        self._menu_t0 = 0.0
        self._menu_hue = 0.0

        self._build_menu()
        self._bind_events()
        self._wake_evt = self._create_wake_event()
        self._wake_poll = 0

        self.root.after(60, self.tick)
        self.root.after(200, self._apply_zorder)
        if test_pulse:
            self.root.after(700, self.start_pulse)
        if test_menu:
            self.root.after(700, self.open_timer_menu)
        if test_timer:
            self.root.after(500, lambda: self.set_timer(float(test_timer) / 60.0))
        if test_sink is not None:           # 调试：等同右键勾“置于最底层”
            def _sink():
                self.var_bottom.set(True)
                self._toggle_bottom()
            self.root.after(int(float(test_sink) * 1000), _sink)

    # ---------------- 基础

    def _get_dpi(self):
        try:
            dpi = ctypes.windll.user32.GetDpiForWindow(
                ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id())
            if 48 <= dpi <= 600:
                return dpi
        except Exception:
            pass
        try:
            dc = ctypes.windll.user32.GetDC(0)
            dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88)  # LOGPIXELSX
            ctypes.windll.user32.ReleaseDC(0, dc)
            if 48 <= dpi <= 600:
                return dpi
        except Exception:
            pass
        return 96

    def _cm(self, cm):
        return max(24, int(round(cm / 2.54 * self.dpi)))

    def _pick_fonts(self):
        global FONT_NUM, FONT_CN
        fams = set(tkfont.families())
        for c in ("Comic Sans MS", "Segoe UI Black", "Arial Rounded MT Bold", "Verdana"):
            if c in fams:
                FONT_NUM = c
                break
        else:
            FONT_NUM = "Arial"
        for c in ("微软雅黑", "Microsoft YaHei", "SimHei", "SimSun"):
            if c in fams:
                FONT_CN = c
                break
        else:
            FONT_CN = "TkDefaultFont"

    def _font(self, size, family=None, weight="bold"):
        px = max(1, int(round(size)))
        key = (family or FONT_NUM, px, weight)
        f = self._font_cache.get(key)
        if f is None:
            if len(self._font_cache) > 260:      # 脉冲放大时会临时产生大量字号
                self._font_cache.clear()
            f = tkfont.Font(family=key[0], size=-px, weight=key[2])
            self._font_cache[key] = f
        return f

    def _load_cfg(self):
        try:
            with open(CFG_PATH, "r", encoding="utf-8") as fp:
                return json.load(fp)
        except Exception:
            return {}

    def _save_cfg(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            self.cfg["x"], self.cfg["y"] = self.x, self.y
            self.cfg["bottom"] = self.bottom_mode
            with open(CFG_PATH, "w", encoding="utf-8") as fp:
                json.dump(self.cfg, fp, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _clamp(self, x, y, w, h):
        wa = get_workarea()
        x = max(wa[0] - w // 3, min(x, wa[2] - w * 2 // 3))
        y = max(wa[1] - h // 3, min(y, wa[3] - h * 2 // 3))
        return int(x), int(y)

    def _raise_top(self):
        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                            ctypes.c_int, ctypes.c_uint]
            user32.SetWindowPos.restype = ctypes.c_int
            # HWND_TOPMOST=-1, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE
            user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(-1),
                                0, 0, 0, 0, 0x0013)
        except Exception:
            pass

    def _send_to_bottom(self):
        """压到所有普通窗口之下（只在桌面之上），不挡其他工作。"""
        try:
            self.root.attributes("-topmost", False)
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                            ctypes.c_int, ctypes.c_uint]
            user32.SetWindowPos.restype = ctypes.c_int
            # HWND_BOTTOM=1, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE
            user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(1),
                                0, 0, 0, 0, 0x0013)
        except Exception:
            pass

    def _apply_zorder(self):
        """按当前模式把窗口放回它该在的层级（放大动画期间强制最上层）。"""
        if self.mode == "pulse" or not self.bottom_mode:
            self._raise_top()
        else:
            self._send_to_bottom()

    def _toggle_bottom(self):
        self.bottom_mode = bool(self.var_bottom.get())
        self._save_cfg()
        self._apply_zorder()

    # ---------------- 把沉底的时钟叫回来（双击桌面图标触发）

    def _create_wake_event(self):
        try:
            k32 = ctypes.windll.kernel32
            k32.CreateEventW.restype = ctypes.c_void_p
            k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k32.WaitForSingleObject.restype = ctypes.c_uint
            h = k32.CreateEventW(None, False, False, WAKE_EVENT_NAME)
            return h or None
        except Exception:
            return None

    def _check_wake(self):
        if not self._wake_evt:
            return
        try:
            if ctypes.windll.kernel32.WaitForSingleObject(
                    ctypes.c_void_p(self._wake_evt), 0) != 0:
                return
        except Exception:
            return
        # 被唤醒：取消沉底并浮到最上层
        self.bottom_mode = False
        try:
            self.var_bottom.set(False)
        except Exception:
            pass
        self._save_cfg()
        self._raise_top()
        if self.mode == "clock":
            self._last_sec = -1
            self.draw_clock()

    # ---------------- 右键菜单 / 事件

    def _build_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="立刻试一次（放大三次）", command=self.start_pulse)
        self.menu.add_command(label="定时…", command=self.open_timer_menu)
        self.menu.add_command(label="取消定时", command=self.cancel_timer)
        self._idx_cancel = self.menu.index("end")
        self.menu.add_separator()
        self.var_bottom = tk.BooleanVar(value=self.bottom_mode)
        self.menu.add_checkbutton(label="置于最底层（不挡其他窗口）", variable=self.var_bottom,
                                  command=self._toggle_bottom)
        self.var_startup = tk.BooleanVar(value=os.path.exists(STARTUP_FILE))
        self.menu.add_checkbutton(label="开机自动启动", variable=self.var_startup,
                                  command=self._toggle_startup)
        self.menu.add_separator()
        self.menu.add_command(label="退出", command=self.quit)

    def _toggle_startup(self):
        try:
            os.makedirs(STARTUP_DIR, exist_ok=True)
            if self.var_startup.get():
                target = os.path.abspath(sys.argv[0])
                pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if not os.path.exists(pyw):
                    pyw = sys.executable
                with open(STARTUP_FILE, "w", encoding="mbcs") as fp:
                    fp.write('Set s = CreateObject("WScript.Shell")\r\n')
                    fp.write('s.Run """%s"" ""%s""", 0, False\r\n' % (pyw, target))
            else:
                if os.path.exists(STARTUP_FILE):
                    os.remove(STARTUP_FILE)
        except Exception:
            pass

    def _bind_events(self):
        c = self.canvas
        c.bind("<Button-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_drag)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-Button-1>", lambda e: self.open_timer_menu())
        c.bind("<Button-3>", self._on_menu)

    def _on_press(self, e):
        if self._menu_win is not None:      # 点一下时钟先收起下拉框
            self.close_timer_menu()
            self._drag = None
            return
        if self.mode == "pulse":
            self._drag = None
            return
        self._drag = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y())

    def _on_drag(self, e):
        if not self._drag:
            return
        sx, sy, wx, wy = self._drag
        nx = wx + (e.x_root - sx)
        ny = wy + (e.y_root - sy)
        self.x, self.y = max(-self.w // 3, nx), max(-self.h // 3, ny)
        self.root.geometry(f"{self.root.winfo_width()}x{self.root.winfo_height()}+{self.x}+{self.y}")

    def _on_release(self, e):
        if self._drag:
            self.x, self.y = self.root.winfo_x(), self.root.winfo_y()
            self._save_cfg()
        self._drag = None

    def _on_menu(self, e):
        if self.target_ts:
            remain = max(0, int(round(self.target_ts - time.time())))
            self.menu.entryconfigure(self._idx_cancel,
                                     label="取消定时（剩 %02d:%02d）" % (remain // 60, remain % 60))
        else:
            self.menu.entryconfigure(self._idx_cancel, label="取消定时")
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    # ---------------- 下拉框（定时选择）

    def open_timer_menu(self):
        if self.mode == "pulse":
            return
        if self._menu_win is not None:
            self.close_timer_menu()
            return

        n = len(TIMER_OPTIONS)
        mw = max(230, int(self.w * 0.60))
        row_h = max(36, int(self.h * 0.150))
        gap = max(4, int(row_h * 0.14))
        pad = max(8, int(row_h * 0.26))
        mh = pad * 2 + n * row_h + (n - 1) * gap

        wa = get_workarea()
        mx = self.x
        my = self.y - mh - max(6, int(self.h * 0.03))
        if my < wa[1] + 4:
            my = self.y + self.h + max(6, int(self.h * 0.03))
        mx = max(wa[0] + 4, min(mx, wa[2] - mw - 4))
        my = max(wa[1] + 4, min(my, wa[3] - mh - 4))

        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry("%dx%d+%d+%d" % (mw, mh, mx, my))
        win.configure(bg=KEY_COLOR)
        try:
            win.attributes("-transparentcolor", KEY_COLOR)
        except tk.TclError:
            win.configure(bg="#40305a")

        cv = tk.Canvas(win, bg=KEY_COLOR, highlightthickness=0, bd=0, width=mw, height=mh)
        cv.pack(fill="both", expand=True)

        hue = (time.time() * 5.0) % 360
        paint_bg(cv, mw, mh, min(mh, mw) * 0.15, hue, 120, 0.30, 0.99, 0.94,
                 ring=hsv(hue + 15, 0.62, 0.52))

        f = self._font(row_h * 0.50, FONT_CN)
        self._menu_rows = []
        for i, mins in enumerate(TIMER_OPTIONS):
            y1 = pad + i * (row_h + gap)
            y2 = y1 + row_h
            pill = cv.create_polygon(round_rect_flat(pad, y1, mw - pad, y2, row_h * 0.44),
                                     fill="#ffffff", outline="")
            dcx, dcy = pad + row_h * 0.46, (y1 + y2) / 2.0
            dr = row_h * 0.155
            cv.create_oval(dcx - dr, dcy - dr, dcx + dr, dcy + dr,
                           fill=hsv((hue + i * 26) % 360, 0.74, 1.0), outline="")
            cv.create_text(dcx + row_h * 0.52, dcy + row_h * 0.02, text="%d 分钟" % mins,
                           font=f, fill="#3a2b52", anchor="w")
            self._menu_rows.append({"pill": pill, "y1": y1, "y2": y2})

        cv.bind("<Motion>", self._menu_motion)
        cv.bind("<Leave>", lambda e: self._menu_hilite(-1))
        cv.bind("<Button-1>", self._menu_click)
        win.bind("<Escape>", lambda e: self.close_timer_menu())
        win.bind("<FocusOut>", self._menu_focusout)

        self._menu_win = win
        self._menu_cv = cv
        self._menu_hue = hue
        self._menu_hover = -1
        self._menu_t0 = time.time()

        def _grab():
            try:
                win.focus_force()
            except tk.TclError:
                pass
        win.after(40, _grab)

    def _menu_row_at(self, y):
        for i, row in enumerate(self._menu_rows):
            if row["y1"] <= y <= row["y2"]:
                return i
        return -1

    def _menu_hilite(self, idx):
        if self._menu_win is None or idx == self._menu_hover:
            return
        if self._menu_hover >= 0 and self._menu_hover < len(self._menu_rows):
            try:
                self._menu_cv.itemconfig(self._menu_rows[self._menu_hover]["pill"], fill="#ffffff")
            except tk.TclError:
                return
        self._menu_hover = idx
        if 0 <= idx < len(self._menu_rows):
            try:
                self._menu_cv.itemconfig(self._menu_rows[idx]["pill"],
                                         fill=hsv((self._menu_hue + 55) % 360, 0.26, 1.0))
            except tk.TclError:
                pass

    def _menu_motion(self, e):
        self._menu_hilite(self._menu_row_at(e.y))

    def _menu_click(self, e):
        idx = self._menu_row_at(e.y)
        if 0 <= idx < len(TIMER_OPTIONS):
            self.pick_timer(TIMER_OPTIONS[idx])

    def _menu_focusout(self, e=None):
        if time.time() - self._menu_t0 < 0.35:   # 刚弹出的瞬间不吃掉焦点丢失
            return
        self.close_timer_menu()

    def close_timer_menu(self):
        win = self._menu_win
        self._menu_win = None
        self._menu_cv = None
        self._menu_rows = []
        self._menu_hover = -1
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    def pick_timer(self, minutes):
        self.close_timer_menu()
        self.set_timer(minutes)

    def set_timer(self, minutes):
        self.timer_total = max(1.0, float(minutes) * 60.0)
        self.target_ts = time.time() + self.timer_total
        self.mode = "clock"
        self._last_sec = -1
        self.draw_clock()

    def cancel_timer(self):
        self.target_ts = None
        self.timer_total = 0.0
        self._last_sec = -1
        self.draw_clock()

    def timer_cycle(self):
        if not self.target_ts or self.timer_total <= 0:
            return 0.0
        passed = self.timer_total - (self.target_ts - time.time())
        return max(0.0, min(1.0, passed / self.timer_total))

    # ---------------- 主循环

    def tick(self):
        now = time.perf_counter()
        dt = min(0.2, max(0.001, now - self._last_tick))
        self._last_tick = now
        try:
            if self.mode == "pulse":
                self._tick_pulse(now)
                delay = 25
            else:
                sec = int(time.time())
                if sec != self._last_sec:
                    self._last_sec = sec
                    self.draw_clock()
                self.check_trigger()
                self._wake_poll += 1
                if self._wake_poll >= 3:      # 约每 0.36 秒看一次是否被双击图标唤醒
                    self._wake_poll = 0
                    self._check_wake()
                delay = 120
        except Exception:
            self._log_error()
            delay = 500
        self.root.after(delay, self.tick)

    def _log_error(self):
        try:
            import traceback
            os.makedirs(APP_DIR, exist_ok=True)
            with open(LOG_PATH, "a", encoding="utf-8") as fp:
                fp.write("---- %s ----\n" % datetime.datetime.now().isoformat())
                fp.write(traceback.format_exc())
        except Exception:
            pass

    # ---------------- 时钟绘制

    def draw_clock(self, w=None, h=None):
        cv = self.canvas
        w = self.w if w is None else w
        h = self.h if h is None else h
        cv.delete("all")
        now = datetime.datetime.now()
        ts = time.time()
        ink = hsv(356, 0.90, 0.28)          # 深茄红描边色
        paint_tomato(cv, w, h)

        cycle = 1.0 if self.mode == "pulse" else self.timer_cycle()

        # 蒂下：倒计时进度条
        bar_x1, bar_x2 = w * 0.265, w * 0.735
        bar_h = max(4.0, h * 0.017)
        bar_y = h * 0.352
        track = hsv(6, 0.20, 1.0)
        hot = hsv(44, 0.72, 1.0)
        cv.create_line(bar_x1, bar_y, bar_x2, bar_y, width=int(bar_h),
                       fill=track, capstyle="round")
        if cycle > 0.012:
            cv.create_line(bar_x1, bar_y, bar_x1 + (bar_x2 - bar_x1) * cycle, bar_y,
                           width=int(bar_h), fill=hot, capstyle="round")
        for bx, bc in ((bar_x1, track), (bar_x2, track)):
            dr = bar_h * 0.62
            cv.create_oval(bx - dr, bar_y - dr, bx + dr, bar_y + dr,
                           fill=bc, outline="")

        # 时间
        hh = now.strftime("%H")
        mm = now.strftime("%M")
        ss = now.strftime("%S")
        f_main, f_sec, size_main, gap = self._fit_fonts(hh, mm, ss, w, h)

        sec_w = f_sec.measure(ss)
        m_hh = f_main.measure(hh)
        m_mm = f_main.measure(mm)
        total = m_hh + gap + m_mm + gap * 0.9 + sec_w
        x0 = (w - total) / 2.0
        ys = h * 0.556

        txt_fill, txt_out = "#ffffff", ink
        ow = max(2, int(size_main * 0.045))
        outline_text(cv, x0, ys, hh, f_main, txt_fill, txt_out, ow, anchor="w")
        xc1 = x0 + m_hh + gap * 0.5
        outline_text(cv, x0 + m_hh + gap * 1.45, ys, mm, f_main, txt_fill, txt_out, ow, anchor="w")
        # 冒号（呼吸脉动，始终可见）
        pulse = 1.0 + 0.14 * math.sin(ts * 2 * math.pi * 1.2)
        dot_r = size_main * 0.085 * pulse
        for dy in (-size_main * 0.155, size_main * 0.155):
            cv.create_oval(xc1 - dot_r, ys + dy - dot_r, xc1 + dot_r, ys + dy + dot_r,
                           fill="#fff6c9", outline=txt_out, width=max(2, int(dot_r * 0.5)))
        # 秒
        outline_text(cv, x0 + m_hh + gap + m_mm + gap * 0.9,
                     ys + size_main * 0.185, ss, f_sec, "#fff3b0", txt_out,
                     max(2, int(ow * 0.8)), anchor="w")

        # 底部：倒计时（无日期）
        f_small = self._font(h * 0.116, FONT_CN)
        if self.target_ts:
            remain = max(0, int(round(self.target_ts - ts)))
            label = "%02d:%02d" % (remain // 60, remain % 60)
            col = "#fff3b0"
        else:
            label = "双击定时"
            col = "#ffffff"
        outline_text(cv, w * 0.5, h * 0.868, label, f_small, col, txt_out,
                     max(2, int(h * 0.013)), anchor="center")

    def _fit_fonts(self, hh, mm, ss, w, h):
        size = int(h * 0.440)
        gap = size * 0.30
        _, _, rx, _ = tomato_geom(w, h)
        avail = rx * 1.53
        f_main = self._font(size)
        f_sec = self._font(size * 0.44)
        for _ in range(5):
            total = f_main.measure(hh) + gap + f_main.measure(mm) + gap * 0.9 + f_sec.measure(ss)
            if total <= avail:
                break
            k = avail / total * 0.985
            size = max(12, int(size * k))
            gap = size * 0.30
            f_main = self._font(size)
            f_sec = self._font(size * 0.44)
        return f_main, f_sec, size, gap

    # ---------------- 到点放大（两次来回共三次）

    def check_trigger(self):
        if self.mode != "clock" or self.target_ts is None:
            return
        if time.time() >= self.target_ts:
            self.target_ts = None
            self.timer_total = 0.0
            self.start_pulse()

    def start_pulse(self):
        if self.mode == "pulse":
            return
        self.close_timer_menu()
        self.mode = "pulse"
        self._pulse_t0 = time.perf_counter()
        self._last_tick = self._pulse_t0
        self._pulse_cx = self.x + self.w / 2.0
        self._pulse_cy = self.y + self.h / 2.0
        self._keep_pulse_on_screen()
        self._raise_top()

    def _keep_pulse_on_screen(self):
        """放大到 2 倍时，把中心点往屏幕内收，避免被屏幕边缘切掉。"""
        wa = get_workarea()
        mw, mh = self.w * PULSE_ZOOM, self.h * PULSE_ZOOM
        if wa[2] - wa[0] >= mw:
            self._pulse_cx = min(max(self._pulse_cx, wa[0] + mw / 2.0), wa[2] - mw / 2.0)
        if wa[3] - wa[1] >= mh:
            self._pulse_cy = min(max(self._pulse_cy, wa[1] + mh / 2.0), wa[3] - mh / 2.0)

    def _tick_pulse(self, now):
        el = now - self._pulse_t0
        if el >= PULSE_PERIOD * PULSE_TIMES:
            self.end_pulse()
            return
        p = (el % PULSE_PERIOD) / PULSE_PERIOD
        k = ease_out(p * 2.0) if p < 0.5 else ease_out((1.0 - p) * 2.0)
        self._apply_scale(1.0 + (PULSE_ZOOM - 1.0) * k)
        self._raise_cd -= 0.03
        if self._raise_cd <= 0:
            self._raise_cd = 0.4
            self._raise_top()

    def _apply_scale(self, k):
        nw = max(48, int(round(self.w * k)))
        nh = max(24, int(round(self.h * k)))
        nx = int(round(self._pulse_cx - nw / 2.0))
        ny = int(round(self._pulse_cy - nh / 2.0))
        self.root.geometry("%dx%d+%d+%d" % (nw, nh, nx, ny))
        try:
            self.root.update_idletasks()   # 让 Canvas 先跟上新尺寸，否则画面只画在左上角
        except tk.TclError:
            return
        if DEBUG_LOG:
            try:
                with open(os.path.join(APP_DIR, "pulse.log"), "a", encoding="utf-8") as fp:
                    fp.write("t=%.3f k=%.3f req=%dx%d real=%dx%d\n" % (
                        time.perf_counter() - self._pulse_t0, k, nw, nh,
                        self.root.winfo_width(), self.root.winfo_height()))
            except Exception:
                pass
        self.draw_clock(nw, nh)

    def end_pulse(self):
        self.mode = "clock"
        self.root.geometry("%dx%d+%d+%d" % (self.w, self.h, self.x, self.y))
        try:
            self.root.update_idletasks()
        except tk.TclError:
            pass
        self._last_sec = -1
        self._last_tick = time.perf_counter()
        self.draw_clock()
        # 放大结束后先留在最上层，并自动解除沉底；想让它沉回去就右键勾“置于最底层”
        self.bottom_mode = False
        try:
            self.var_bottom.set(False)
        except Exception:
            pass
        self._save_cfg()
        self._raise_top()

    def quit(self):
        self._save_cfg()
        self.close_timer_menu()
        try:
            self.root.destroy()
        except Exception:
            pass


_MUTEX = None


def already_running():
    """单实例检查：已有时钟在跑就不再开第二个。"""
    global _MUTEX
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = ctypes.c_void_p
        _MUTEX = k32.CreateMutexW(None, False, "CuteClock_SingleInstance_Mutex")
        return k32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return False


def signal_wake():
    """通知已在运行的时钟浮上来（沉底模式时用双击图标把它叫回来）。"""
    try:
        k32 = ctypes.windll.kernel32
        k32.OpenEventW.restype = ctypes.c_void_p
        k32.SetEvent.argtypes = [ctypes.c_void_p]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k32.OpenEventW(0x0002, False, WAKE_EVENT_NAME)   # EVENT_MODIFY_STATE
        if not h:
            return False
        k32.SetEvent(ctypes.c_void_p(h))
        k32.CloseHandle(ctypes.c_void_p(h))
        return True
    except Exception:
        return False


def main():
    sec = None
    sink = None
    for a in sys.argv:
        if a.startswith("--timer="):
            try:
                sec = float(a.split("=", 1)[1])
            except ValueError:
                pass
        elif a.startswith("--sink"):
            try:
                sink = float(a.split("=", 1)[1]) if "=" in a else 0.9
            except ValueError:
                sink = 0.9
    app = CuteClock(test_pulse="--pulse" in sys.argv, test_menu="--menu" in sys.argv,
                    test_timer=sec, test_sink=sink)
    try:
        app.root.mainloop()
    except KeyboardInterrupt:
        app.quit()


if __name__ == "__main__":
    if already_running():
        signal_wake()      # 双击图标 = 把（可能沉在底下的）时钟叫回最上层
        sys.exit(0)
    main()
