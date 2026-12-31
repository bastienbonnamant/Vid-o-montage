"""EMOM 30' v3 — votre voix (extraits de la vidéo 2133) + sous-titres dynamiques + b-roll de la séance, charte Karteria.
Usage: v3.py <src_dir> <b44.wav> <out.mp4>"""
import sys, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
VOICE_WAV = sys.argv.pop(2)
from v2 import *          # S, OUT, helpers visuels (grain_text, slam, Clip, ...)
import audio as A

# ---------------------------------------------------------------- script (texte corrigé d'après la transcription)
TAIL = 2.2
# bloc "face" : (b_start, b_end, [(src_a, src_b, texte)])
FACE = {
 "A": (2.8, 4.75, [(2.94, 4.57, "Ok, entraînement du jour !")]),
 "B": (6.3, 11.4, [(6.43, 11.25, "À base de kettlebell, poids du corps, lesté avec un gilet.")]),
 "C": (21.0, 24.7, [(21.13, 24.5, "C'est un EMOM de 30 minutes. Il y a 6 tours à faire.")]),
 "J": (84.0, 88.9, [(84.28, 88.7, "Voilà, bon courage !")]),
}
# bloc "move" : titre, reps, matériel, voix [(src_a, src_b, texte)], b-roll [(c_start, zoom, cx, cy)]
MOVES = [
 ("POMPES LESTÉES", "12 REPS", "", [(26.1, 27.7, "Minute 1 : 12 pompes.")], [(8, 1.5, .42, .60), (12, 1.9, .45, .70)]),
 ("GORILLA ROW", "8 REPS", "2 KETTLEBELLS · 16 KG", [(31.9, 36.9, "Minute 2 : avec les kettlebells de 16, les deux en même temps. Ce sera du gorilla row.")], [(60, 1.5, .42, .58), (66, 1.9, .42, .64)]),
 ("FLOOR PRESS", "6 REPS / CÔTÉ", "KETTLEBELL · 20 KG", [(40.0, 46.7, "Minute 3 : on se met au sol, floor press avec une kettlebell de 20 kilos. 6 d'un côté, 6 de l'autre.")], [(98, 1.5, .42, .66), (104, 1.9, .40, .70)]),
 ("GORILLA ROW", "6 REPS / CÔTÉ", "1 KETTLEBELL · 32 KG", [(52.3, 57.7, "Minute 4 : ce sera du rowing, mais cette fois avec la kettlebell de 32."), (59.3, 61.6, "6 d'un côté, 6 de l'autre.")], [(187, 1.5, .42, .58), (192, 1.9, .42, .64)]),
 ("HALO", "6 REPS / CÔTÉ", "KETTLEBELL · 16 KG", [(72.2, 78.2, "Et dernier mouvement : kettlebell de 16 pour les épaules et le gainage. Du halo !")], [(252, 1.5, .45, .55), (256, 1.9, .45, .55)]),
]
GAP = 0.12
blocks = []   # dict(t0,t1,kind,...)
caps = []     # (texte, t_a, t_b)
voice_parts = []  # (src_a, src_b, out_t)
t = 0.0
FLASH_END = len(FLASH) * T_FLASH
blocks.append(dict(t0=0, t1=FLASH_END, kind="flash"))
blocks.append(dict(t0=FLASH_END, t1=FLASH_END + 2.1, kind="title"))
t = FLASH_END + 2.1
def add_caps(text, ta, tb):
    words = text.split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(" ".join(cur)) >= 11 or w_.endswith((".", "!", ":", ",")): chunks.append(" ".join(cur)); cur = []
    if cur: chunks.append(" ".join(cur))
    tot = sum(len(c) + 2 for c in chunks); x = ta
    for c in chunks:
        d = (tb - ta) * (len(c) + 2) / tot; caps.append((c, x, x + d)); x += d
for key in ("A", "B", "C"):
    s0, s1, voices = FACE[key]; d = s1 - s0
    blocks.append(dict(t0=t, t1=t + d, kind="face", src=("b", s0)))
    for a, b, txt in voices:
        voice_parts.append((a, b, t + a - s0)); add_caps(txt, t + a - s0, t + b - s0)
    t += d
for mi, (name, reps, gear, voices, broll) in enumerate(MOVES):
    vt = t + .15; vstart = vt
    for a, b, txt in voices:
        voice_parts.append((a, b, vt)); add_caps(txt, vt, vt + (b - a)); vt += (b - a) + GAP
    d = (vt - t) + TAIL; mid = t + d * 0.5
    blocks.append(dict(t0=t, t1=mid, kind="move", src=("c",) + broll[0], mi=mi, first=True))
    blocks.append(dict(t0=mid, t1=t + d, kind="move", src=("c",) + broll[1], mi=mi, first=False))
    t += d
s0, s1, voices = FACE["J"]; d = s1 - s0
blocks.append(dict(t0=t, t1=t + d, kind="face", src=("b", s0), outro=True))
for a, b, txt in voices: voice_parts.append((a, b, t + a - s0)); add_caps(txt, t + a - s0, t + b - s0)
t += d; T_END3 = t; TOTAL = t + 3.2
blocks.append(dict(t0=t, t1=TOTAL, kind="end"))
TITLE_T0 = FLASH_END

_cs = {}
def cap_sprite(txt, h=104):
    if (txt, h) in _cs: return _cs[(txt, h)]
    g = grain_text(txt.upper(), h, 0.68)
    sh = Image.new("RGBA", (g.width + 40, g.height + 40), (0, 0, 0, 0))
    al = g.split()[3]; m = Image.new("L", sh.size, 0); m.paste(al, (20, 20))
    m = m.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(5))
    m = m.point(lambda v: min(255, int(v * 1.7)))
    blk = Image.new("RGBA", sh.size, (0, 0, 0, 255)); blk.putalpha(m); blk.alpha_composite(g, (20, 20))
    _cs[(txt, h)] = blk; return blk

def frame3(t, bl, clip, lt):
    k = bl["kind"]
    if k == "flash":
        fr = clip.frame(); fr = fr if fr is not None else np.zeros((H, W, 3), np.uint8)
        base = Image.fromarray(punch(fr, lt)).convert("RGBA"); brand_header(base)
    elif k == "title" or k == "end":
        return render_frame(t, dict(bl, **{"2": 0}) if False else (bl["t0"], bl["t1"], k, ("a", 29.0)), clip, lt)
    else:
        fr = clip.frame(); fr = fr if fr is not None else np.zeros((H, W, 3), np.uint8)
        base = Image.fromarray(punch(fr, lt)).convert("RGBA"); base.alpha_composite(SHADE); brand_header(base)
        if k == "move":
            tg = np.zeros((H, W, 4), np.uint8); tg[..., 3] = (np.clip(1 - np.arange(H) / 760, 0, 1) ** 1.2 * 215).astype(np.uint8)[:, None].repeat(W, 1)
            base.alpha_composite(Image.fromarray(tg, "RGBA")); brand_header(base)
            name, reps, gear = MOVES[bl["mi"]][:3]
            ts = t - (bl["t0"] if bl["first"] else bl["t0"])
            if bl["first"]:
                paste(base, dashed_frame(940, 170), W / 2, 330, 1.0, ease_out(lt / .12))
                slam(base, grain_text(name, 100, 0.66), W / 2, 330, lt, 0.0, 0.25)
                slam(base, grain_text(reps, 128, 0.66), W / 2, 500, lt, 0.2, 0.25)
                if gear: slam(base, grain_text(gear, 46, 0.76, FR), W / 2, 610, lt, 0.4, 0.2, 1.3)
            else:
                slam(base, grain_text(reps, 100, 0.66), W / 2, 330, lt, 0.0, 0.2, 1.3)
                if gear: slam(base, grain_text(gear, 44, 0.76, FR), W / 2, 430, lt, 0.0, 0.2, 1.2)
        if k == "face" and bl.get("outro") and t > bl["t0"] + 0.4:
            slam(base, grain_text("6 TOURS = 30 MIN", 120, 0.66), W / 2, 330, t, bl["t0"] + .4, .25)
    for txt, a, b in caps:
        if a <= t < b + 0.05:
            sp = cap_sprite(txt); slam(base, sp, W / 2, 1620 if k != "face" else 1560, t, a, 0.14, 1.35); break
    d = ImageDraw.Draw(base); d.rectangle([0, H - 12, W, H], fill=(0, 0, 0, 90)); d.rectangle([0, H - 12, int(W * t / TOTAL), H], fill=(255, 106, 0, 255))
    return np.asarray(base.convert("RGB"))

def make_clip(bl, flash_i=None):
    d = bl["t1"] - bl["t0"]
    if bl["kind"] == "flash": return None
    if bl["kind"] == "title": return Clip("a", 29.0, d, 1.0, .5, .5)
    if bl["kind"] == "end": return None
    s = bl["src"]
    if bl["kind"] == "face": return Clip(s[0], s[1], d, 1.0, .5, .5)
    return Clip(s[0], s[1], d, s[2], s[3], s[4])

def render3():
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", f"{S}/v3_silent.mp4"], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS); cur = None; clip = None; fi = 0
    for f in range(n):
        t = f / FPS
        i = max(j for j, b in enumerate(blocks) if b["t0"] <= t + 1e-6); bl = blocks[i]
        if bl["kind"] == "flash":
            fi = min(int(t / T_FLASH), len(FLASH) - 1)
            if cur != ("f", fi):
                if clip: clip.close()
                clip = Clip(FLASH[fi][0], FLASH[fi][1], T_FLASH, 1.5, .42, .62); cur = ("f", fi)
        elif cur != i:
            if clip: clip.close()
            clip = make_clip(bl); cur = i
        lt = t - (bl["t0"] if bl["kind"] != "flash" else fi * T_FLASH)
        fr = frame3(t, bl, clip, lt)
        if lt < 0.07 and f > 0: fr = np.clip(fr.astype(np.int16) + int(80 * (1 - lt / 0.07)), 0, 255).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    if clip: clip.close()
    enc.stdin.close(); enc.wait()

def audio3():
    SR = A.SR; N = A.sec(TOTAL + .5)
    w = wave.open(VOICE_WAV); src = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768; w.close()
    voice = np.zeros(N)
    for a, b, ot in voice_parts:
        seg = src[A.sec(max(0, a - .08)):A.sec(b + .12)].copy()
        seg = A.fast_hp(seg, 80); seg /= (np.percentile(np.abs(seg), 99.5) + 1e-9); seg *= .8
        n_ = len(seg); seg[:A.sec(.03)] *= np.linspace(0, 1, A.sec(.03)); seg[-A.sec(.06):] *= np.linspace(1, 0, A.sec(.06))
        A.add(voice, seg, ot - .08)
    voice = np.tanh(voice * 1.5) / np.tanh(1.5) * .95; voice += .2 * A.fast_hp(voice, 2500)
    def add(buf, sig, t_, g=1.0):
        if t_ < 0: sig = sig[A.sec(-t_):]; t_ = 0
        if len(sig): A.add(buf, sig, t_, g)
    music = np.zeros(N); sfx = np.zeros(N)
    k_ = A.kick(1.0); h_ = A.hat(False); ho = A.hat(True); cl = A.clap(); notes = [55.0, 55.0, 65.41, 55.0, 82.41, 73.42, 65.41, 49.0]
    t_ = 0.0; bi = 0
    while t_ < TOTAL:
        if t_ >= TITLE_T0 and t_ < T_END3 + .1:
            add(music, k_, t_, .95); add(music, ho, t_ + B / 2, .5)
            if bi % 2: add(music, cl, t_, .5)
            for j in range(2): add(music, h_, t_ + B * j / 2 + B / 4, .4); add(music, A.bass(notes[(bi * 2 + j) % 8], .2), t_ + B * j / 2, .55)
        elif t_ >= T_END3 + .1:
            if bi % 2 == 0: add(music, k_, t_, .7)
        elif bi % 2 == 0: add(music, A.kick(.7), t_, .5)
        t_ += B; bi += 1
    add(music, A.pad(TOTAL, [110, 130.81, 164.81, 220]), 0, .6)
    # ducking sous la voix
    env = np.convolve(np.abs(voice), np.ones(A.sec(.08)) / A.sec(.08), "same"); env = np.convolve(env, np.ones(A.sec(.25)) / A.sec(.25), "same")
    env = np.clip(env / .12, 0, 1); music *= (1 - .78 * env)
    for i in range(len(FLASH)): add(sfx, A.tick(), i * T_FLASH, .9); add(sfx, A.whoosh(.25), max(0, i * T_FLASH - .1), .5)
    add(sfx, A.riser(FLASH_END), 0, .55)
    add(sfx, A.impact(1.4, 1.0), TITLE_T0, .9); add(sfx, A.impact(1.0, .6), TITLE_T0 + .35, .65); add(sfx, A.pop(), TITLE_T0 + .35, .8); add(sfx, A.impact(1.1, .8), TITLE_T0 + .6, .8)
    for bl in blocks[2:]:
        if bl["kind"] in ("face", "move"):
            add(sfx, A.whoosh(.45), bl["t0"] - .28, .5); add(sfx, A.tick(), bl["t0"], .8)
        if bl["kind"] == "move" and bl["first"]:
            add(sfx, A.impact(1.0, .8), bl["t0"], .75); add(sfx, A.pop(), bl["t0"] + .2, .7); add(sfx, A.ding(1046 + 70 * bl["mi"]), bl["t0"] + .4, .45)
    for c, a, b in caps: add(sfx, A.tick(), a, .35)
    add(sfx, A.riser(.9), T_END3 - .9, .5); add(sfx, A.impact(1.6, 1.1), T_END3, 1.0); add(sfx, A.impact(1.0, .7), T_END3 + .35, .8)
    add(sfx, A.ding(1318), T_END3 + .8, .7); add(sfx, A.ding(1760), T_END3 + 1.5, .5)
    mix = voice * 1.15 + music * .42 + sfx * .5
    fo = np.ones(N); n_fo = A.sec(.8); i0 = A.sec(TOTAL) - n_fo; fo[i0:A.sec(TOTAL)] = np.linspace(1, 0, n_fo); fo[A.sec(TOTAL):] = 0
    mix *= fo; mix = np.tanh(mix * 1.05) / np.tanh(1.05); mix /= np.max(np.abs(mix)) / .93; mix = mix[:A.sec(TOTAL)]
    st = np.stack([mix, mix], 1); w = wave.open(f"{S}/v3_mix.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype("<i2").tobytes()); w.close()

if __name__ == "__main__":
    print("durée", round(TOTAL, 1), "blocs", len(blocks), "voix", len(voice_parts))
    audio3(); render3()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{S}/v3_silent.mp4", "-i", f"{S}/v3_mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT], check=True)
