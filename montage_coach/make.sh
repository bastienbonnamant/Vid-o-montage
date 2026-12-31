#!/bin/bash
# Usage: make.sh <dossier_de_travail> <sortie.mp4>
# 1) rendu image (python)  2) audio  3) sous-titres  4) passe finale ffmpeg (étalonnage + sous-titres + mux)
set -e
S=${1:?dossier de travail}; OUT=${2:?sortie}; D=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$S"
[ -f "$S/silent.mp4" ] || python3 "$D/render.py" "$S/silent.mp4"
python3 "$D/build_audio.py" "$S/mix.wav"
python3 "$D/build_subs.py" "$S/subs.ass" > /dev/null
# étalonnage : contraste léger, saturation, teinte chaude (bronze), vignette douce, netteté
VF="eq=contrast=1.06:saturation=1.18:brightness=-0.01,colorbalance=rs=0.03:gs=0.0:bs=-0.04:rm=0.04:bm=-0.04:rh=0.03:bh=-0.03,unsharp=5:5:0.7:3:3:0.0,vignette=PI/6,ass=$S/subs.ass:fontsdir=/usr/share/fonts/opentype/inter"
ffmpeg -v error -y -i "$S/silent.mp4" -i "$S/mix.wav" -vf "$VF" -c:v libx264 -preset medium -crf 21 -maxrate 14M -bufsize 28M -pix_fmt yuv420p \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT"
