"""Rendu image : plein cadre + zooms, écran splité, bandeaux, pastille, flashs.
Usage: render.py <out_silent.mp4> [preview_dir t1 t2 ...]   (temps de sortie, en s)"""
import math, subprocess, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import *

_f = {}
def font(size, w="Black"):
    k = (size, w)
    if k not in _f:
        _f[k] = ImageFont.truetype(FD % w, size)
    return _f[k]

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))
def ease_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3
def ease_io(x):
    x = clamp(x); return x * x * (3 - 2 * x)
def ease_back(x):
    x = clamp(x); c1 = 1.7; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


class Reader:
    def __init__(self, ss, dur, speed=1.0):
        vf = "fps=30" if speed == 1.0 else f"setpts=PTS/{speed},fps=30"
        cmd = ["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur * speed + 0.3), "-i", SRC,
               "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        self.last = None
    def frame(self):
        n = SRC_W * SRC_H * 3
        b = self.p.stdout.read(n)
        if len(b) == n:
            self.last = Image.frombytes("RGB", (SRC_W, SRC_H), b)
        return self.last
    def close(self):
        try:
            self.p.kill(); self.p.stdout.close(); self.p.wait()
        except Exception:
            pass


def crop(img, cx, cy, cw, ow, oh):
    """Recadre img autour de (cx, cy) (px source), largeur cw, au ratio ow:oh. Sous-pixel."""
    ch = cw * oh / ow
    x0 = clamp(cx - cw / 2, 0, SRC_W - cw)
    y0 = clamp(cy - ch / 2, 0, SRC_H - ch)
    return img.transform((ow, oh), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BICUBIC)


def seg_at(t_src):
    for s in SEG:
        if s[0] <= t_src < s[1]:
            return s
    return SEG[-1]


def label_at(t_src):
    for s in LABELS:
        if s[0] <= t_src < s[1]:
            return s
    return None


def draw_chip(img, tag, text, t_in, t_loc, t_left):
    """Bandeau en haut : pastille sombre (tag) + texte bronze. Pop-in puis sortie."""
    d = ImageDraw.Draw(img)
    ft, fx = font(46, "Black"), font(46, "ExtraBold")
    pad = 26
    wt = d.textlength(tag, font=ft) + pad * 2
    wx = d.textlength(text, font=fx) + pad * 2
    total = wt + wx
    h = 92
    p = ease_back(t_loc / 0.35)
    out = ease_io((0.22 - t_left) / 0.22) if t_left < 0.22 else 0
    y = 250 - (1 - clamp(p, 0, 1.15)) * 170 - out * 170
    x0 = (W - total) / 2
    # ombre
    sh = Image.new("RGBA", (int(total) + 60, h + 60), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.rounded_rectangle((30, 38, 30 + total, 38 + h), 46, fill=(0, 0, 0, 120))
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    img.paste(sh, (int(x0 - 30), int(y - 30)), sh)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, y, x0 + total, y + h), 46, fill=BRONZE)
    d.rounded_rectangle((x0, y, x0 + wt, y + h), 46, fill=DARK)
    d.rectangle((x0 + wt - 46, y, x0 + wt, y + h), fill=DARK)
    d.text((x0 + pad, y + h / 2 + 2), tag, font=ft, fill=ORANGE, anchor="lm")
    d.text((x0 + wt + pad, y + h / 2 + 2), text, font=fx, fill=DARK, anchor="lm")


def draw_sticker(img, text, loc):
    s = 340
    L = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    d.ellipse((10, 10, s - 10, s - 10), fill=DARK + (255,), outline=ORANGE + (255,), width=12)
    d.text((s / 2, s / 2 - 28), text, font=font(120, "Black"), fill=ORANGE, anchor="mm")
    d.text((s / 2, s / 2 + 70), "ON AIME", font=font(38, "Black"), fill=CREAM, anchor="mm")
    k = ease_back(loc / 0.4)
    sc = max(0.01, k * (1 + 0.04 * math.sin(loc * 9)))
    L = L.rotate(-12 + 5 * math.sin(loc * 6), resample=Image.BICUBIC, expand=True)
    L = L.resize((int(L.width * sc), int(L.height * sc)), Image.BICUBIC)
    img.paste(L, (int(790 - L.width / 2), int(560 - L.height / 2)), L)


def compose(main, t_src, broll, i):
    seg = seg_at(t_src)
    t0, t1 = seg[0], seg[1]
    loc = t_src - t0
    pr = clamp(loc / (t1 - t0))
    # le "punch" : léger sur-zoom à chaque coupe, qui retombe
    kick = 1 + 0.07 * math.exp(-loc * 9)
    if seg[2] == 'full':
        z0, z1, ax, ay = seg[3:7]
        z = (z0 + (z1 - z0) * ease_io(pr)) * kick
        cw = SRC_W / z
        img = crop(main, ax * SRC_W, ay * SRC_H, cw, W, H)
    else:
        b_start, b_speed, b_cy, b_zoom = seg[3:7]
        zb = (1.0 + 0.08 * ease_io(pr)) * kick
        bottom = crop(main, 360, 560, SRC_W / zb, W, 960)
        top_z = b_zoom * (1 + 0.05 * pr) * (1 + 0.05 * math.exp(-loc * 9))
        top = crop(broll, 360, b_cy, SRC_W / top_z, W, 960) if broll else None
        slide = ease_out(loc / 0.25)
        slide_out = ease_io((0.25 - (t1 - t_src)) / 0.25) if (t1 - t_src) < 0.25 and seg_at(t1 + 0.01)[2] != 'split' else 0
        full = crop(main, 360, 520, SRC_W / 1.0, W, H)
        img = full if slide < 1 or slide_out > 0 else Image.new("RGB", (W, H))
        img.paste(bottom, (0, 960))
        ty = int(-960 + 960 * slide - 960 * slide_out)
        if top is not None:
            img.paste(top, (0, ty))
        d = ImageDraw.Draw(img)
        # filet bronze + ombre à la jointure
        sy = ty + 960
        if 0 < sy < H:
            d.rectangle((0, sy - 5, W, sy + 5), fill=BRONZE)
    # bandeau
    lab = label_at(t_src)
    if lab:
        draw_chip(img, lab[2], lab[3], lab[0], t_src - lab[0], lab[1] - t_src)
    if STICKER[0] <= t_src < STICKER[1]:
        draw_sticker(img, STICKER[2], t_src - STICKER[0])
    # flash blanc sur les coupes fortes
    for f in FLASH:
        dt = t_src - f
        if 0 <= dt < 0.12:
            a = (1 - dt / 0.12) * 0.55
            img = Image.blend(img, Image.new("RGB", (W, H), CREAM), a)
    return img


def main():
    out = sys.argv[1]
    prev = sys.argv[2:]
    if prev and prev[0] != "-":
        pdir = prev[0]; times = [float(x) for x in prev[1:]]
        os.makedirs(pdir, exist_ok=True)
        for tt in times:
            ts = tt + T0
            seg = seg_at(ts)
            rm = Reader(max(0, ts - 0.05), 0.3)
            m = rm.frame(); rm.close()
            br = None
            if seg[2] == 'split':
                rb = Reader(seg[3] + (ts - seg[0]) * seg[4], 0.3, 1.0); br = rb.frame(); rb.close()
            compose(m, ts, br, 0).save(f"{pdir}/p_{tt:05.1f}.png")
        return
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "12",
                            "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    START = int(os.environ.get('START_FRAME', 0))
    main_r = Reader(T0 + START / FPS, DUR + 0.2)
    broll = None; cur = None
    for i in range(START, N_FRAMES):
        t_src = T0 + i / FPS
        m = main_r.frame()
        seg = seg_at(t_src)
        if seg[2] == 'split':
            if cur is not seg:
                if broll: broll.close()
                broll = Reader(seg[3], (seg[1] - seg[0]) + 0.5, seg[4]); cur = seg
            bf = broll.frame()
        else:
            bf = None; cur = seg
        enc.stdin.write(compose(m, t_src, bf, i).tobytes())
        if i % 150 == 0:
            print("frame", i, "/", N_FRAMES, flush=True)
    enc.stdin.close(); enc.wait()


if __name__ == "__main__":
    main()
