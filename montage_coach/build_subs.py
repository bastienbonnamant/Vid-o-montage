"""Sous-titres dynamiques ASS : mots par paquets de 2-3, mot actif en bronze orangé, pop à chaque paquet."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import *

HERE = os.path.dirname(os.path.abspath(__file__))
# corrections de la transcription (mot reconnu -> mot réel)
FIX = {"OK,": "OK", "Allo.": None}
STOP = {"de", "du", "à", "un", "une", "la", "le", "les", "des", "et", "pour", "sur", "d", "l", "avec", "en", "on", "ce"}


def load_words():
    words = []
    for seg in json.load(open(f"{HERE}/transcription_whisper.json")):
        for w in seg["w"]:
            t = w["w"].strip()
            if t in FIX:
                t = FIX[t]
                if t is None:
                    continue
            words.append([t, w["s"], w["e"]])
    # recolle les apostrophes : d 'un -> d'un
    out = []
    for t, s, e in words:
        if t.startswith("'") and out:
            out[-1][0] += t; out[-1][2] = e
        elif out and out[-1][0].endswith(("d", "l")) and t.startswith("'"):
            out[-1][0] += t
        else:
            out.append([t, s, e])
    # d'un / l'autre : le 'd' + "'un" ont été collés ; "d" seul suivi de "un"
    fixed = []
    for t, s, e in out:
        if fixed and fixed[-1][0] in ("d", "l") and t in ("un", "autre"):
            fixed[-1][0] += "'" + t; fixed[-1][2] = e
        else:
            fixed.append([t, s, e])
    return fixed


def chunks(words):
    res, cur = [], []
    for w in words:
        cur.append(w)
        txt = w[0]
        chars = sum(len(x[0]) + 1 for x in cur)
        punct = txt[-1] in ".,?!"
        last_stop = txt.lower().strip(".,") in STOP or txt.strip(".,").isdigit()
        if punct or (len(cur) >= 3 and not last_stop) or (chars >= 20 and not last_stop) or (len(cur) >= 4 and not txt.strip(".,").isdigit()):
            res.append(cur); cur = []
    if cur:
        res.append(cur)
    return res


def ts(t):
    t = max(t, 0)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_color(rgb):  # ASS = BGR
    return "&H%02X%02X%02X&" % (rgb[2], rgb[1], rgb[0])


def y_at(t_src):
    for s in SEG:
        if s[0] <= t_src < s[1]:
            return 960 if s[2] == 'split' else 1230
    return 1230


def build(path):
    ws = load_words()
    cs = chunks(ws)
    ev = []
    for ci, ch in enumerate(cs):
        c_start = ch[0][1] - 0.04
        nxt = cs[ci + 1][0][1] - 0.04 if ci + 1 < len(cs) else ch[-1][2] + 0.3
        c_end = min(nxt, ch[-1][2] + 0.45)
        c_end = max(c_end, ch[-1][2] + 0.05)
        yy = y_at(c_start)
        # un évènement par état (mot actif)
        for k in range(len(ch)):
            a = c_start if k == 0 else ch[k][1]
            b = c_end if k == len(ch) - 1 else ch[k + 1][1]
            parts = []
            est = sum(len(w[0]) * (100 if is_key(w[0].upper().strip('.,?!')) else 84) * 0.66 for w in ch) + 30 * len(ch)
            fit = min(1.0, 920 / est)
            for j, (t, s, e) in enumerate(ch):
                T = t.upper().strip(".,?!")
                if t.endswith(("EMOM",)):
                    pass
                size = int((100 if is_key(T) else 84) * fit)
                col = ass_color(ORANGE) if j == k else "&HFFFFFF&"
                parts.append("{\\fs%d\\c%s}%s" % (size, col, T))
            pop = ""
            if k == 0:
                pop = "\\fscx70\\fscy70\\t(0,110,\\fscx112\\fscy112)\\t(110,200,\\fscx100\\fscy100)"
            text = "{\\an5\\pos(540,%d)\\bord9\\shad4%s}" % (yy, pop) + " ".join(parts)
            ev.append((o(a), o(b), text))
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Inter Display Black,84,&HFFFFFF&,&HFFFFFF&,&H0B0F14&,&H80000000,0,0,0,0,100,100,0,0,1,9,4,5,60,60,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(path, "w") as f:
        f.write(hdr)
        for a, b, t in ev:
            f.write(f"Dialogue: 0,{ts(a)},{ts(b)},Default,,0,0,0,,{t}\n")
    return cs


if __name__ == "__main__":
    cs = build(sys.argv[1])
    for c in cs:
        print(f"{o(c[0][1]):6.2f}", " ".join(w[0] for w in c))
