"""Preview EMOM 30' : hook + intro + 5 mouvements + outro. Usage: preview.py <src_dir> <out.mp4>"""
import subprocess, sys, numpy as np, wave
S, OUT = sys.argv[1], sys.argv[2]
FB = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
W, H = 1080, 1920
# (source, start, dur, zoom, cx, cy) ; cx/cy = centre du recadrage (fraction)
SEG = [
 ("hook", None, 2.2, 0, 0, 0),
 ("a", 29.0, 2.6, 1.0, .5, .5),     # on enfile le gilet
 ("b", 4.0, 3.4, 1.0, .5, .5),      # intro face caméra
 ("b", 9.0, 2.6, 1.0, .5, .5),
 ("c", 8.0, 4.4, 1.55, .42, .64),   # pompes
 ("c", 57.0, 4.4, 1.55, .42, .66),  # gorilla row 2x16
 ("c", 98.0, 4.4, 1.55, .42, .70),  # floor press
 ("c", 187.0, 4.4, 1.55, .42, .66), # row 1x32
 ("c", 252.0, 4.4, 1.55, .45, .62), # halo
 ("end", None, 3.0, 0, 0, 0),
]
t0 = [0]
for s in SEG: t0.append(t0[-1] + s[2])
TOTAL = t0[-1]
def esc(s): return s.replace("'", "\u2019").replace(":", "\\:")

caps = []  # (texte, t_in, t_out, couleur, taille, y)
def cap(txt, a, b, col="white", size=96, y=1330): caps.append((txt, a, b, col, size, y))
# hook
cap("TON BRÛLE-GRAS", 0.15, 2.1, "black", 120, 760); cap("DE 30 MINUTES", 0.15, 2.1, "black", 120, 900)
# intro (sous-titres mot par mot, mon propre texte)
intro = [("EMOM", 2.3), ("30 MINUTES", 2.9), ("1 MOUVEMENT", 3.9), ("PAR MINUTE", 4.6), ("5 MOUVEMENTS", 5.6), ("6 TOURS", 6.5),
         ("GILET LESTÉ", 7.3), ("+ KETTLEBELLS", 8.1)]
ends = [2.9, 3.9, 4.6, 5.6, 6.5, 7.3, 8.1, 9.0]
for (w, a), e in zip(intro, ends):
    cap(w, a, e, "#FFD60A" if w in ("EMOM", "6 TOURS") else "white", 110, 1330)
MOVES = [("1 · POMPES LESTÉES", "12 REPS", ""), ("2 · GORILLA ROW", "8 REPS", "2 KETTLEBELLS DE 16 KG"),
         ("3 · FLOOR PRESS", "6 REPS / CÔTÉ", "KETTLEBELL 20 KG"), ("4 · GORILLA ROW", "6 REPS / CÔTÉ", "1 KETTLEBELL DE 32 KG"),
         ("5 · HALO", "6 REPS / CÔTÉ", "KETTLEBELL 16 KG")]
extra = []
for i, (n, r, k) in enumerate(MOVES):
    a = t0[4 + i]; b = a + 4.4
    extra.append((n, r, k, a, b))

def pop(a, size):  # animation d'apparition (rebond)
    return f"{size}*(0.6+0.4*min(1,(t-{a})/0.12))+{size}*0.08*max(0,1-(t-{a})/0.25)"

f = []; inputs = []
for i, (src, ss, d, z, cx, cy) in enumerate(SEG):
    if src == "hook":
        f.append(f"color=c=white:s={W}x{H}:r=30:d={d}[v{i}]")
    elif src == "end":
        f.append(f"color=c=0x0a0a0e:s={W}x{H}:r=30:d={d}[v{i}]")
    else:
        ow, oh = int(W * z), int(H * z)
        x = f"max(0,min({ow}-{W},{cx}*{ow}-{W}/2))"; y = f"max(0,min({oh}-{H},{cy}*{oh}-{H}/2))"
        inputs += ["-ss", str(ss), "-t", str(d), "-i", f"{S}/{src}.mp4"]; k = len(inputs) // 6 - 1
        f.append(f"[{k}:v]setpts=PTS-STARTPTS,fps=30,scale={ow}:{oh}:flags=lanczos,crop={W}:{H}:'{x}':'{y}',setsar=1,eq=contrast=1.08:saturation=1.2[v{i}]")
f.append("".join(f"[v{i}]" for i in range(len(SEG))) + f"concat=n={len(SEG)}:v=1:a=0[base]")
dt = []
for txt, a, b, col, size, y in caps:
    bw = 8 if col != "black" else 0
    dt.append(f"drawtext=fontfile={FB}:text='{esc(txt)}':fontcolor={col}:fontsize='{pop(a,size)}':x=(w-text_w)/2:y={y}-text_h/2:borderw={bw}:bordercolor=black:enable='between(t,{a},{b})'")
for n, r, k, a, b in extra:
    dt.append(f"drawbox=x=0:y=0:w={W}:h=330:color=black@0.55:t=fill:enable='between(t,{a},{b})'")
    dt.append(f"drawtext=fontfile={FB}:text='{esc(n)}':fontcolor=white:fontsize='{pop(a,74)}':x=(w-text_w)/2:y=70:enable='between(t,{a},{b})'")
    dt.append(f"drawtext=fontfile={FB}:text='{esc(r)}':fontcolor=#FFD60A:fontsize='{pop(a+0.15,120)}':x=(w-text_w)/2:y=150:enable='between(t,{a},{b})'")
    if k:
        dt.append(f"drawtext=fontfile={FB}:text='{esc(k)}':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=285:enable='between(t,{a},{b})'")
# barre de progression des 5 mouvements + fin
e0 = t0[-2]
dt.append(f"drawtext=fontfile={FB}:text='6 TOURS':fontcolor=#FFD60A:fontsize='{pop(e0,200)}':x=(w-text_w)/2:y=760:enable='gte(t,{e0})'")
dt.append(f"drawtext=fontfile={FB}:text='= 30 MINUTES':fontcolor=white:fontsize='{pop(e0+.2,110)}':x=(w-text_w)/2:y=1000:enable='gte(t,{e0})'")
dt.append(f"drawtext=fontfile={FB}:text='ENREGISTRE LA SÉANCE':fontcolor=white:fontsize='{pop(e0+.5,60)}':x=(w-text_w)/2:y=1300:enable='gte(t,{e0+.5})'")
dt.append(f"drawbox=x=0:y={H-14}:w=iw:h=14:color=black@0.35:t=fill,drawbox=x=0:y={H-14}:w='min(iw,iw*t/{TOTAL})':h=14:color=#FFD60A:t=fill")
f.append("[base]" + ",".join(dt) + "[v]")

# musique synthétique : beat 128 bpm
SR = 44100; n = int(TOTAL * SR); m = np.zeros(n); rng = np.random.default_rng(3)
beat = 60 / 128
for k in range(int(TOTAL / beat)):
    i = int(k * beat * SR); L = int(.18 * SR); tt = np.arange(L) / SR
    kick = np.sin(2 * np.pi * (45 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
    m[i:i+L] += kick[:max(0, min(L, n-i))] * .8 if i < n else 0
    j = i + int(beat / 2 * SR); L2 = int(.05 * SR)
    if j + L2 < n: m[j:j+L2] += rng.normal(0, 1, L2) * np.exp(-np.arange(L2) / SR * 90) * .12
    if k % 2 and i + int(.12*SR) < n:
        L3 = int(.12 * SR); m[i:i+L3] += rng.normal(0, 1, L3) * np.exp(-np.arange(L3) / SR * 35) * .18
m = np.clip(m / max(1e-9, abs(m).max()) * .6, -1, 1)
w = wave.open(f"{S}/music.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((m * 32767).astype(np.int16).tobytes()); w.close()

open(f"{S}/graph.txt","w").write(";".join(f))
r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-i", f"{S}/music.wav", "-filter_complex_script", f"{S}/graph.txt", "-map", "[v]", "-map", f"{len(inputs)//6}:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", str(TOTAL), OUT], capture_output=True, text=True)
print(r.stderr[-1500:])
