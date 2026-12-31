"""Audio : voix nettoyée + musique synthétique (calme -> énergique au drop) + SFX calés sur le montage."""
import os, subprocess, sys, wave, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE) + "/montage")
import audio as A   # synthés du dépôt : kick, hat, clap, bass, whoosh, impact, pop, ding, riser, tick, pad
from audio import SR, sec, add, fast_lp, fast_hp, band, env_exp
from timeline import *
import build_subs

rng = np.random.default_rng(11)
TOTAL = DUR
N = sec(TOTAL + 0.5)

NOTE = {"A": 220.0, "F": 174.61, "C": 261.63, "G": 196.0}
CHORDS = {"A": [220.0, 261.63, 329.63], "F": [174.61, 220.0, 261.63], "C": [261.63, 329.63, 392.0], "G": [196.0, 246.94, 293.66]}
PROG = ["A", "F", "C", "G"]


def voice_track():
    # nettoyage : passe-haut, débruitage léger, compression, présence
    af = ("highpass=f=85,afftdn=nr=10:nf=-30,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3500:t=q:w=1.2:g=3,"
          "acompressor=threshold=-22dB:ratio=3.5:attack=4:release=90:makeup=5,alimiter=limit=0.95")
    cmd = ["ffmpeg", "-v", "error", "-ss", str(T0), "-t", str(DUR), "-i", SRC, "-vn", "-af", af,
           "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[:len(x)] = x[:N]
    return out


def softpluck(f, dur=0.3, bright=2500):
    n = sec(dur)
    t = np.arange(n) / SR
    x = (2 * ((t * f) % 1) - 1) + 0.6 * (2 * ((t * f * 1.005) % 1) - 1)
    x = fast_lp(x, bright)
    return x * np.minimum(1, t * 400) * np.exp(-t * 9) * 0.5


def stab(freqs, dur=0.22):
    n = sec(dur)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f in freqs:
        for d in (0.994, 1.006):
            x += 2 * ((t * f * d) % 1) - 1
    x = fast_lp(x, 3200)
    return x * np.minimum(1, t * 600) * np.exp(-t * 11) * 0.22


def snare():
    n = sec(0.2)
    t = np.arange(n) / SR
    x = band(rng.standard_normal(n), 1500, 7500) * np.exp(-t * 20) + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28) * 0.5
    return x * 0.8


def sine_sub(f, dur):
    n = sec(dur)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * np.minimum(1, t * 40) * np.minimum(1, (dur - t) * 25) * 0.8


def music():
    calm = np.zeros(N); energ = np.zeros(N)
    t_drop = o(DROP)
    # ---------------- calme : 88 bpm ----------------
    bpm = 88; beat = 60 / bpm; bar = beat * 4
    t = 0.0; bi = 0
    while t < t_drop + 0.2:
        ch = PROG[(bi // 1) % 4]
        for fr in CHORDS[ch]:
            add(calm, A.pad(bar + 0.6, [fr / 2, fr]), t, 0.35)
        add(calm, sine_sub(NOTE[ch] / 2, bar * 0.95), t, 0.5)
        for j in range(8):
            nf = CHORDS[ch][[0, 1, 2, 1, 0, 2, 1, 2][j]] * 2
            add(calm, softpluck(nf, 0.35, 1800), t + j * beat / 2, 0.30)
        for j in (0, 2):
            add(calm, A.kick(0.5), t + j * beat, 0.5)
        for j in range(8):
            add(calm, A.hat(False), t + j * beat / 2 + beat / 4 * (j % 2 == 1) * 0, 0.12 if j % 2 else 0.07)
        t += bar; bi += 1
    # ---------------- énergique : 128 bpm, démarre pile au drop ----------------
    bpm = 128; beat = 60 / bpm; bar = beat * 4
    t = t_drop; bi = 0
    pump = np.ones(N)
    k = A.kick(1.0); cl = A.clap(); ho = A.hat(True); hc = A.hat(False)
    while t < TOTAL + 0.3:
        ch = PROG[bi % 4]
        root = NOTE[ch] / 2
        for fr in CHORDS[ch]:
            add(energ, A.pad(bar + 0.3, [fr, fr * 2]), t, 0.28)
        for j in range(4):
            tb = t + j * beat
            add(energ, k, tb, 0.95)
            i0 = sec(tb); n = min(sec(0.28), N - i0)
            if n > 0:
                pump[i0:i0 + n] *= 1 - 0.65 * np.exp(-np.arange(n) / SR * 9)
            if j % 2 == 1:
                add(energ, cl, tb, 0.55)
            add(energ, ho, tb + beat / 2, 0.45)
            for q in range(4):
                add(energ, hc, tb + q * beat / 4, 0.18 if q % 2 else 0.28)
        for j in range(8):  # basse en croches
            f = root * (2 if j in (3, 6) else 1)
            add(energ, A.bass(f, 0.2), t + j * beat / 2, 0.6)
        for j in range(16):  # arpège
            nf = CHORDS[ch][[0, 1, 2, 1][j % 4]] * (4 if j % 8 < 4 else 2)
            add(energ, softpluck(nf, 0.2, 4200), t + j * beat / 4, 0.26)
        if bi % 2 == 1:      # stabs
            for pos in (0.0, 0.75, 1.5):
                add(energ, stab(CHORDS[ch], 0.2), t + pos * beat, 0.8)
        t += bar; bi += 1
    energ *= pump
    # build avant le drop : roulement de caisse claire + riser
    sn = snare()
    dur_b = 2.0
    nsn = 16
    for q in range(nsn):
        tt = t_drop - dur_b + (q / nsn) ** 0.8 * dur_b
        add(energ, sn, tt, 0.25 + 0.55 * q / nsn)
    add(energ, A.riser(dur_b), t_drop - dur_b, 0.75)
    # enveloppes calm / energ
    tt = np.arange(N) / SR
    calm *= np.clip((t_drop - 0.15 - tt) / 1.6, 0, 1) * np.clip(tt / 0.6, 0, 1)
    energ *= (tt >= t_drop - 2.0)
    fo = np.clip((TOTAL - 0.1 - tt) / 1.2, 0, 1)
    energ *= fo
    return calm, energ


def sfx():
    s = np.zeros(N)
    # whoosh + impact sur chaque coupe forte
    for tcut in FLASH:
        t = o(tcut)
        if t < 0.3: continue
        add(s, A.whoosh(0.5, up=True), t - 0.32, 0.45)
        add(s, A.impact(0.8, 0.7), t, 0.45)
    # petits pops sur les coupes de zoom (sauf celles déjà traitées)
    for sg in SEG:
        if sg[0] in FLASH or sg[0] <= T0 + 0.01:
            continue
        add(s, A.whoosh(0.28, up=False), o(sg[0]) - 0.15, 0.3)
        add(s, A.tick(), o(sg[0]), 0.7)
    # pastille 39 €
    add(s, A.pop(), o(STICKER[0]), 0.9)
    add(s, A.ding(1318), o(STICKER[0]) + 0.05, 0.6)
    # pop sur les mots clés en début de paquet
    cs = build_subs.chunks(build_subs.load_words())
    last = -9
    for ch in cs:
        for w in ch:
            T = w[0].upper().strip(".,?!")
            if is_key(T) and w[1] - last > 0.9 and o(w[1]) > 0.5:
                add(s, A.pop(), o(w[1]), 0.5); last = w[1]
                break
    # chip : petit swish quand un bandeau apparaît
    for lab in LABELS:
        add(s, A.whoosh(0.3, up=True), o(lab[0]) - 0.1, 0.25)
    # bon courage -> riser vers le drop + gros impact
    add(s, A.impact(1.6, 1.1), o(DROP), 0.9)
    # fin
    add(s, A.impact(1.4, 0.9), o(73.4), 0.6)
    add(s, A.ding(1046), o(73.5), 0.6)
    return s


def main(out):
    voice = voice_track()
    calm, energ = music()
    sf = sfx()
    # ducking : la musique baisse sous la voix (seulement quand elle parle fort)
    env = np.abs(voice)
    k_ = sec(0.05); env = np.convolve(env, np.ones(k_) / k_, mode="same")
    env = np.convolve(env, np.ones(sec(0.18)) / sec(0.18), mode="same")
    env = np.clip(env / 0.12, 0, 1)
    t_drop = o(DROP)
    tt = np.arange(N) / SR
    speech = tt < t_drop - 0.4
    duck = 1 - 0.62 * env * speech - 0.25 * env * (~speech)
    music_bus = (calm * 0.62 + energ * 1.75) * duck
    # voix du circuit (respirations, kettlebells) plus discrète
    vgain = np.where(tt < t_drop - 0.2, 1.0, 0.7)
    mix = voice * vgain * 1.0 + music_bus * 0.9 + sf * 0.8
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix = mix[:sec(TOTAL)]
    st = np.stack([mix, mix], axis=1)
    tmp = out + ".raw.wav"
    w = wave.open(tmp, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(st, -1, 1) * 32767).astype("<i2").tobytes()); w.close()
    # loudnorm réseaux sociaux (-14 LUFS)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "44100", out], check=True)
    os.remove(tmp)
    print("audio ok", TOTAL)


if __name__ == "__main__":
    main(sys.argv[1])
