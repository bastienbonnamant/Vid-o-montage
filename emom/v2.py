"""EMOM 30' v2 — charte Karteria (dégradé brûlé/orange, texte blanc granuleux condensé, cadres pointillés),
montage calé sur les temps (124 bpm) + sound design. Usage: v2.py <src_dir> <out.mp4>"""
import sys, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/montage")
import audio as A

S, OUT = sys.argv[1], sys.argv[2]
W, H, FPS = 1080, 1920, 30
BPM = 124; B = 60 / BPM
FD = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FR = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
rng = np.random.default_rng(11)

# ------------------------------------------------------------------ timeline
FLASH = [("c", 9), ("c", 62), ("c", 100), ("c", 254)]          # 4 flashs d'ouverture
T_FLASH = 0.24
T_TITLE = round(len(FLASH) * T_FLASH / B + 0.01) * B            # 2 temps
INTRO_BEATS = 8
T_INTRO = T_TITLE + INTRO_BEATS * B
INTRO_CLIPS = [("b", 3.0, 4), ("b", 9.0, 4), ("b", 14.0, 3), ("b", 22.0, 3)]   # (src, start, beats)
T_MOVES = T_INTRO + sum(c[2] for c in INTRO_CLIPS) * B
MOVES = [  # titre, reps, matériel, [(start, zoom, cx, cy) x2]
 ("POMPES LESTÉES", "12 REPS", "", [(8, 1.5, .42, .60), (12.5, 1.9, .45, .70)]),
 ("GORILLA ROW", "8 REPS", "2 KETTLEBELLS · 16 KG", [(60, 1.5, .42, .58), (66, 1.9, .42, .64)]),
 ("FLOOR PRESS", "6 REPS / CÔTÉ", "KETTLEBELL · 20 KG", [(98, 1.5, .42, .66), (104, 1.9, .40, .70)]),
 ("GORILLA ROW", "6 REPS / CÔTÉ", "1 KETTLEBELL · 32 KG", [(187, 1.5, .42, .58), (192, 1.9, .42, .64)]),
 ("HALO", "6 REPS / CÔTÉ", "KETTLEBELL · 16 KG", [(252, 1.5, .45, .55), (256, 1.9, .45, .55)]),
]
MB = 4                                                          # temps par sous-plan
T_END = T_MOVES + len(MOVES) * 2 * MB * B
TOTAL = T_END + 8 * B

# ------------------------------------------------------------------ outils visuels
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def back(x):
    x = clamp(x); c = 2.2; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip(0.55 * xx / W + 0.55 * yy / H - 0.1, 0, 1) ** 1.3          # coin haut-gauche sombre -> bas-droite orange
    c0 = np.array([30, 3, 0], np.float32); c1 = np.array([255, 92, 0], np.float32)
    img = c0 + (c1 - c0) * t[..., None]
    img += rng.normal(0, 14, (H, W, 1)).astype(np.float32)               # grain
    return np.clip(img, 0, 255).astype(np.uint8)
BG = make_bg()

_cache = {}
def grain_text(txt, h, cond=0.70, font=FD, color=(235, 235, 235)):
    """texte blanc granuleux, condensé (hauteur de capitale ~h)."""
    k = (txt, h, cond, font)
    if k in _cache: return _cache[k]
    f = ImageFont.truetype(font, int(h * 1.38))
    bb = f.getbbox(txt); w, hh = bb[2] - bb[0], bb[3] - bb[1]
    im = Image.new("L", (w + 8, hh + 8), 0)
    ImageDraw.Draw(im).text((4 - bb[0], 4 - bb[1]), txt, font=f, fill=255)
    im = im.resize((max(1, int(im.width * cond)), im.height), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    n = rng.random(a.shape)
    a = a * np.where(n < 0.16, 0.25, 1.0)                                # trous de grain
    col = np.zeros(a.shape + (4,), np.uint8)
    shade = rng.integers(200, 256, a.shape)
    for c in range(3): col[..., c] = np.minimum(shade, color[c])
    col[..., 3] = (a * 255).astype(np.uint8)
    out = Image.fromarray(col, "RGBA"); _cache[k] = out; return out

def dashed_frame(w, h, col=(235, 235, 235), th=5, dash=26, gap=16):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for x in range(0, w, dash + gap):
        d.rectangle([x, 0, min(w, x + dash), th], fill=col); d.rectangle([x, h - th, min(w, x + dash), h], fill=col)
    for y in range(0, h, dash + gap):
        d.rectangle([0, y, th, min(h, y + dash)], fill=col); d.rectangle([w - th, y, w, min(h, y + dash)], fill=col)
    return im

def paste(base, sprite, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01: return
    s = sprite
    if abs(scale - 1) > 0.01: s = s.resize((max(1, int(s.width * scale)), max(1, int(s.height * scale))), Image.BILINEAR)
    if alpha < 0.99:
        a = np.asarray(s).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); s = Image.fromarray(a, "RGBA")
    base.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))

def slam(base, sprite, cx, cy, t, t0, dur=0.28, start=1.7):
    """arrivée en 'slam' : grand + transparent -> taille réelle, avec rebond."""
    if t < t0: return
    p = clamp((t - t0) / dur); sc = 1 + (start - 1) * (1 - back(p)); paste(base, sprite, cx, cy, sc, ease_out(p * 2))

def brand_header(base, a=1.0):
    d = ImageDraw.Draw(base); f = ImageFont.truetype(FR, 34)
    for txt, x, anc in (("K A R T E R I A", 62, "la"), ("C O A C H I N G", W - 56, "ra")):
        d.text((x, 62), txt, font=f, fill=(255, 255, 255, int(255 * a)), anchor=anc)

BOTTOM_SHADE = None
def shade():
    g = np.zeros((H, W, 4), np.uint8)
    ramp = np.clip((np.arange(H) - H * 0.52) / (H * 0.48), 0, 1) ** 1.4
    g[..., 3] = (ramp[:, None] * 200).astype(np.uint8)
    top = np.clip(1 - np.arange(H) / 260, 0, 1)
    g[..., 3] = np.maximum(g[..., 3], (top[:, None] * 120).astype(np.uint8))
    return Image.fromarray(g, "RGBA")
SHADE = shade()

# ------------------------------------------------------------------ lecture des plans
class Clip:
    def __init__(self, src, ss, dur, z=1.0, cx=.5, cy=.5):
        ow, oh = int(W * z), int(H * z)
        x = f"max(0\\,min({ow - W}\\,{cx}*{ow}-{W / 2}))"; y = f"max(0\\,min({oh - H}\\,{cy}*{oh}-{H / 2}))"
        vf = f"scale={ow}:{oh}:flags=lanczos,crop={W}:{H}:{x}:{y},eq=contrast=1.1:saturation=1.2:brightness=-0.02,fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur + .3), "-i", f"{S}/{src}.mp4", "-vf", vf,
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None
    def frame(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: self.last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        return self.last
    def close(self):
        try: self.p.kill(); self.p.stdout.close(); self.p.wait()
        except Exception: pass

def punch(arr, t_since, amt=0.09, dur=0.22):
    if t_since >= dur: return arr
    k = 1 + amt * (1 - ease_out(t_since / dur))
    im = Image.fromarray(arr); w, h = int(W * k), int(H * k)
    im = im.resize((w, h), Image.BILINEAR); return np.asarray(im.crop(((w - W) // 2, (h - H) // 2, (w - W) // 2 + W, (h - H) // 2 + H)))

# ------------------------------------------------------------------ plan de plans
shots = []   # (t0, t1, kind, args)
t = 0.0
for src, ss in FLASH: shots.append((t, t + T_FLASH, "clip", (src, ss, 1.5, .42, .62))); t += T_FLASH
shots.append((T_TITLE, T_INTRO, "title", ("a", 29.0)))
t = T_INTRO
for src, ss, nb in INTRO_CLIPS: shots.append((t, t + nb * B, "clip", (src, ss, 1.0, .5, .5))); t += nb * B
for mi, (_, _, _, subs) in enumerate(MOVES):
    for si, (ss, z, cx, cy) in enumerate(subs):
        shots.append((t, t + MB * B, "move", ("c", ss, z, cx, cy, mi, si))); t += MB * B
shots.append((T_END, TOTAL, "end", ()))
CUTS = [s[0] for s in shots][1:]

INTRO_CAPS = [("1 MOUVEMENT", 0), ("PAR MINUTE", 1.0), ("5 MOUVEMENTS", 2.0), ("6 TOURS", 3.0), ("= 30 MIN", 4.0), ("GILET LESTÉ", 5.0), ("+ KETTLEBELLS", 6.0), ("PRÊT ?", 7.0)]

def render_frame(t, sh, clip, local_t):
    kind = sh[2]
    if kind == "title":
        base = Image.fromarray(BG).convert("RGBA")
        # vidéo en bas, fondue dans le dégradé
        if clip is not None:
            fr = clip.frame()
            if fr is not None:
                vid = Image.fromarray(punch(fr, local_t)).convert("RGBA")
                crop = vid.crop((0, 380, W, 1300)); m = np.ones(crop.height, np.float32)
                m[:320] = np.linspace(0, 1, 320) ** 1.6
                c = np.asarray(crop).copy(); c[..., 3] = (m[:, None] * 255).astype(np.uint8).repeat(W, 1)
                base.alpha_composite(Image.fromarray(c, "RGBA"), (0, H - crop.height))
        brand_header(base)
        fr1 = dashed_frame(980, 330); fr2 = dashed_frame(980, 250)
        tt = local_t
        e = grain_text("EMOM30", 210, 0.62); paste(base, fr1, W / 2, 330, 1.0, ease_out(tt / .15)); slam(base, e, W / 2, 330, tt, 0.0)
        w_ = grain_text("W    I    T    H", 110, 0.70); slam(base, w_, W / 2, 620, tt, 0.35, 0.22)
        paste(base, fr2, W / 2, 840, 1.0, ease_out((tt - .6) / .15))
        kb = grain_text("KETTLEBELL", 190, 0.62); slam(base, kb, W / 2, 840, tt, 0.6)
        return np.asarray(base.convert("RGB"))
    if kind == "end":
        base = Image.fromarray(BG).convert("RGBA"); brand_header(base)
        tt = local_t
        paste(base, dashed_frame(980, 330), W / 2, 560, 1.0, ease_out(tt / .15))
        slam(base, grain_text("6 TOURS", 270, 0.62), W / 2, 560, tt, 0.0)
        slam(base, grain_text("=  30  MINUTES", 120, 0.70), W / 2, 860, tt, 0.35, 0.25)
        paste(base, dashed_frame(980, 200), W / 2, 1180, 1.0, ease_out((tt - .8) / .15))
        slam(base, grain_text("SAUVEGARDE LA SÉANCE", 58, 0.74), W / 2, 1180, tt, 0.8, 0.22)
        slam(base, grain_text("KARTERIA COACHING", 62, 0.80, FR), W / 2, 1560, tt, 1.5, 0.25, 1.2)
        return np.asarray(base.convert("RGB"))
    fr = clip.frame()
    if fr is None: fr = np.zeros((H, W, 3), np.uint8)
    arr = punch(fr, local_t)
    base = Image.fromarray(arr).convert("RGBA"); base.alpha_composite(SHADE)
    if kind == "clip":                                   # intro face caméra + sous-titres
        brand_header(base)
        bi = (t - T_INTRO) / B
        for i, (txt, tb) in enumerate(INTRO_CAPS):
            t_cap = T_INTRO + tb * B
            nxt = T_INTRO + (INTRO_CAPS[i + 1][1] if i + 1 < len(INTRO_CAPS) else 8) * B
            if t_cap <= t < nxt:
                hot = txt in ("6 TOURS", "= 30 MIN")
                sp = grain_text(txt, 150 if len(txt) < 11 else 118, 0.68)
                p = t - t_cap
                paste(base, dashed_frame(min(1000, sp.width + 90), sp.height + 70), W / 2, 1560, 1.0, ease_out(p / .1))
                slam(base, sp, W / 2, 1560, t, t_cap, 0.2, 1.5)
    elif kind == "move":
        mi, si = sh[3][5], sh[3][6]; name, reps, gear, _ = MOVES[mi]
        brand_header(base)
        tt = local_t
        if si == 0:                                         # le titre arrive au 1er sous-plan
            paste(base, dashed_frame(960, 190), W / 2, 1415, 1.0, ease_out(tt / .12))
            slam(base, grain_text(name, 118, 0.66), W / 2, 1415, tt, 0.0, 0.25)
            slam(base, grain_text(reps, 150, 0.66), W / 2, 1620, tt, 0.18, 0.25)
            if gear: slam(base, grain_text(gear, 52, 0.76, FR), W / 2, 1765, tt, 0.35, 0.2, 1.3)
        else:                                               # rappel plus discret au 2e sous-plan
            slam(base, grain_text(reps, 120, 0.66), W / 2, 1640, tt, 0.0, 0.2, 1.3)
            if gear: slam(base, grain_text(gear, 48, 0.76, FR), W / 2, 1760, tt, 0.0, 0.2, 1.2)
        # barre de progression : 30 minutes
    # barre de progression
    d = ImageDraw.Draw(base); d.rectangle([0, H - 12, W, H], fill=(0, 0, 0, 90)); d.rectangle([0, H - 12, int(W * t / TOTAL), H], fill=(255, 106, 0, 255))
    # flash blanc sur le cut
    return np.asarray(base.convert("RGB"))

def render():
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", f"{S}/v2_silent.mp4"], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS); cur = -1; clip = None
    for f in range(n):
        t = f / FPS
        i = max(j for j, s in enumerate(shots) if s[0] <= t + 1e-6)
        sh = shots[i]
        if i != cur:
            if clip: clip.close()
            clip = None
            a = sh[3] if sh[2] != "end" else ()
            if sh[2] == "clip": clip = Clip(a[0], a[1], sh[1] - sh[0], a[2], a[3], a[4])
            elif sh[2] == "title": clip = Clip(a[0], a[1], sh[1] - sh[0], 1.0, .5, .5)
            elif sh[2] == "move": clip = Clip(a[0], a[1], sh[1] - sh[0], a[2], a[3], a[4])
            cur = i
        fr = render_frame(t, sh, clip, t - sh[0])
        # flash blanc très court au cut
        ts = t - sh[0]
        if ts < 0.07 and i > 0: fr = np.clip(fr.astype(np.int16) + int(90 * (1 - ts / 0.07)), 0, 255).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    if clip: clip.close()
    enc.stdin.close(); enc.wait()

# ------------------------------------------------------------------ audio
def build_audio():
    SR = A.SR; N = A.sec(TOTAL + .5); music = np.zeros(N); sfx = np.zeros(N)
    def add(buf, sig, t, g=1.0):
        if t < 0: sig = sig[A.sec(-t):]; t = 0
        if len(sig): A.add(buf, sig, t, g)
    k = A.kick(1.0); h = A.hat(False); ho = A.hat(True); cl = A.clap()
    notes = [55.0, 55.0, 65.41, 55.0, 82.41, 73.42, 65.41, 49.0]
    t = 0.0; bi = 0
    while t < TOTAL:
        if t >= T_TITLE - 1e-6 and t < T_END:
            add(music, k, t, .95); add(music, ho, t + B / 2, .5)
            if bi % 2 == 1: add(music, cl, t, .55)
            for j in range(2):
                add(music, h, t + B * j / 2 + B / 4, .4); add(music, A.bass(notes[(bi * 2 + j) % 8], .2), t + B * j / 2, .55)
        elif t >= T_END:
            if bi % 2 == 0: add(music, k, t, .7)
        else:
            if bi % 2 == 0: add(music, A.kick(.7), t, .5)
        t += B; bi += 1
    add(music, A.pad(TOTAL, [110, 130.81, 164.81, 220]), 0, .6)
    # sfx
    for i in range(len(FLASH)): add(sfx, A.tick(), i * T_FLASH, .9); add(sfx, A.whoosh(.25), max(0, i * T_FLASH - .1), .5)
    add(sfx, A.riser(T_TITLE), 0, .6)
    add(sfx, A.impact(1.4, 1.0), T_TITLE, .95)                 # slam EMOM30
    add(sfx, A.impact(1.0, .6), T_TITLE + .35, .7); add(sfx, A.pop(), T_TITLE + .35, .8)
    add(sfx, A.impact(1.1, .8), T_TITLE + .6, .85)             # slam KETTLEBELL
    for c in CUTS[len(FLASH):]:
        add(sfx, A.whoosh(.5, up=True), c - .3, .5); add(sfx, A.tick(), c, .8)
    for txt, tb in INTRO_CAPS: add(sfx, A.pop(), T_INTRO + tb * B, .75)
    add(sfx, A.riser(.9), T_MOVES - .9, .5); add(sfx, A.impact(1.2, 1.0), T_MOVES, .8)
    for mi in range(len(MOVES)):
        t0 = T_MOVES + mi * 2 * MB * B
        add(sfx, A.impact(1.0, .9), t0, .85); add(sfx, A.pop(), t0 + .18, .8); add(sfx, A.ding(1046 + 70 * mi), t0 + .35, .5)
        add(sfx, A.impact(.8, .5), t0 + MB * B, .6)
    add(sfx, A.riser(1.0), T_END - 1.0, .55)
    add(sfx, A.impact(1.6, 1.1), T_END, 1.0); add(sfx, A.impact(1.0, .7), T_END + .35, .8)
    add(sfx, A.ding(1318), T_END + .8, .7); add(sfx, A.ding(1760), T_END + 1.5, .5)
    mix = music * .5 + sfx * .6
    fo = np.ones(N); n_fo = A.sec(.8); i0 = A.sec(TOTAL) - n_fo; fo[i0:A.sec(TOTAL)] = np.linspace(1, 0, n_fo); fo[A.sec(TOTAL):] = 0
    mix *= fo; mix = np.tanh(mix * 1.1) / np.tanh(1.1); mix /= np.max(np.abs(mix)) / .93; mix = mix[: A.sec(TOTAL)]
    st = np.stack([mix, mix], 1)
    w = wave.open(f"{S}/v2_mix.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype("<i2").tobytes()); w.close()

if __name__ == "__main__":
    print("durée", round(TOTAL, 2), "s ; titre", round(T_TITLE, 2), "intro", round(T_INTRO, 2), "moves", round(T_MOVES, 2), "end", round(T_END, 2))
    build_audio(); render()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{S}/v2_silent.mp4", "-i", f"{S}/v2_mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", OUT], check=True)
