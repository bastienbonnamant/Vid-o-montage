"""Chronologie du montage (temps SOURCE en secondes, converti en temps de sortie par o())."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/source/video_originale.mp4"
FPS, W, H = 30, 1080, 1920
T0 = 1.9          # on coupe le blanc du début
T_END = 75.7
SRC_W, SRC_H = 720, 1280
DUR = T_END - T0
N_FRAMES = int(DUR * FPS)
DROP = 43.6       # début du circuit = drop musical

# charte : bronze orangé
BRONZE = (205, 127, 50)
ORANGE = (255, 138, 31)
DARK = (20, 15, 11)
CREAM = (255, 243, 230)
FD = "/usr/share/fonts/opentype/inter/InterDisplay-%s.otf"


def o(t):
    return t - T0

# Segments : mode FULL (plein cadre) ou SPLIT (haut = b-roll de l'exercice, bas = toi qui expliques)
# FULL : (t0, t1, 'full', z0, z1, ax, ay)  — z = zoom, (ax, ay) = point d'ancrage (fraction de l'image source)
# SPLIT: (t0, t1, 'split', b_start, b_speed, b_cy, b_zoom)
SEG = [
    (1.9, 4.6, 'full', 1.32, 1.22, 0.50, 0.31),     # accroche, visage
    (4.6, 6.9, 'full', 1.00, 1.07, 0.50, 0.42),     # plan large
    (6.9, 9.4, 'full', 1.42, 1.55, 0.50, 0.37),     # punch-in sur le gilet
    (9.4, 11.55, 'full', 1.22, 1.12, 0.50, 0.31),   # Décathlon 39€
    (11.55, 13.4, 'full', 1.00, 1.10, 0.50, 0.42),  # EMOM
    (13.4, 15.55, 'split', 44.3, 1.0, 880, 1.10),   # pompes
    (15.55, 20.75, 'split', 47.9, 0.9, 700, 1.0),  # gorille row
    (20.75, 27.8, 'split', 52.2, 1.0, 830, 1.15),   # floor press
    (27.8, 34.65, 'split', 61.0, 1.0, 690, 1.0),   # rowing
    (34.65, 39.6, 'split', 68.0, 1.0, 560, 1.00),   # épaules + gainage
    (39.6, 42.7, 'full', 1.00, 1.10, 0.50, 0.42),
    (42.7, 43.6, 'full', 1.15, 1.30, 0.50, 0.28),   # "bon courage" -> lancement
    # --- circuit (musique énergique) ---
    (43.6, 47.9, 'full', 1.50, 1.42, 0.50, 0.70),   # pompes
    (47.9, 52.0, 'full', 1.38, 1.30, 0.50, 0.62),   # gorille row
    (52.0, 56.0, 'full', 1.55, 1.45, 0.50, 0.68),   # floor press (serré)
    (56.0, 60.5, 'full', 1.20, 1.28, 0.50, 0.64),   # floor press (large)
    (60.5, 64.0, 'full', 1.38, 1.30, 0.50, 0.60),   # rowing
    (64.0, 68.0, 'full', 1.12, 1.20, 0.50, 0.60),
    (68.0, 71.0, 'full', 1.25, 1.18, 0.50, 0.42),   # épaules
    (71.0, 73.4, 'full', 1.00, 1.08, 0.50, 0.50),
    (73.4, 75.7, 'full', 1.12, 1.30, 0.50, 0.40),   # outro
]

# Bandeaux (tag, texte)
LABELS = [
    (2.2, 11.4, "AUJOURD'HUI", "KETTLEBELL + GILET LESTÉ"),
    (11.5, 13.45, "EMOM", "30 MIN · 6 TOURS"),
    (13.45, 15.6, "MIN 1", "12 POMPES"),
    (15.6, 20.75, "MIN 2", "GORILLE ROW · 2×16 KG"),
    (20.75, 27.8, "MIN 3", "FLOOR PRESS · 20 KG · 6+6"),
    (27.8, 34.65, "MIN 4", "ROWING · 32 KG · 6+6"),
    (34.65, 41.8, "FINISHER", "ÉPAULES + GAINAGE · 16 KG"),
    (43.9, 47.9, "MIN 1", "12 POMPES"),
    (47.9, 52.0, "MIN 2", "GORILLE ROW · 2×16 KG"),
    (52.0, 60.5, "MIN 3", "FLOOR PRESS · 20 KG · 6+6"),
    (60.5, 68.0, "MIN 4", "ROWING · 32 KG · 6+6"),
    (68.0, 73.3, "FINISHER", "ÉPAULES + GAINAGE · 16 KG"),
    (73.5, 75.7, "LE DÉFI", "TU TIENS LES 30 MIN ?"),
]
STICKER = (9.8, 11.4, "39 €")   # pastille « Décathlon 39€ »

# Mots clés (sous-titres plus gros) : numéros et noms d'exercices
KEYWORDS = {"EMOM", "KETTLEBELL", "POMPES", "GORILLE", "ROW", "FLOOR", "PRESS", "ROWING",
            "GAINAGE", "ÉPAULES", "LESTÉ", "GILET", "DÉCATHLON", "BON", "COURAGE"}
def is_key(w):
    return w in KEYWORDS or any(c.isdigit() for c in w)

# Cuts "forts" (flash + whoosh) en temps source
FLASH = [6.9, 9.4, 13.4, 15.55, 20.75, 27.8, 34.65, 43.6, 47.9, 52.0, 60.5, 68.0, 73.4]
