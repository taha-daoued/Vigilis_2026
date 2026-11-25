"""Rejoue des vidéos de DÉMONSTRATION en lecture seule, fenêtre par fenêtre, avec un modèle de violence (A ou B).

Sert d'illustration qualitative : ces vidéos ne servent jamais à régler un seuil ni un modèle. Même procédure que le diagnostic du
17-18/11/2026 : fenêtres de 5 s, pas de 2,5 s, 16 images régulièrement espacées dans la fenêtre. Seules les probabilités sont écrites
(aucune image, aucun chemin personnel dans la sortie).
Usage (depuis ai/) :
  python violence/replay_windows.py A nom1=chemin1.mp4 nom2=chemin2.mp4 ... --out ../reports/data/violence_demo_replay_A.csv
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vigilis_ai.violence import make_predictor, resolve_violence_model  # noqa: E402

WINDOW_S, STEP_S, N = 5.0, 2.5, 16


def read_frames(path: str):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Impossible d'ouvrir la vidéo : {Path(path).name}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(f, (224, 224)))
    cap.release()
    return frames, fps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant", choices=("A", "B"))
    ap.add_argument("videos", nargs="+", help="nom=chemin")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    name_, weights, thr = resolve_violence_model(args.variant)
    predict = make_predictor(str(weights))
    rows = []
    for spec in args.videos:
        name, path = spec.split("=", 1)
        frames, fps = read_frames(path)
        duration = len(frames) / fps
        start = 0.0
        while start + WINDOW_S <= duration + 1e-6:
            i0, i1 = int(round(start * fps)), min(len(frames) - 1, int(round((start + WINDOW_S) * fps)) - 1)
            sel = [frames[int(i)] for i in np.linspace(i0, i1, N)]
            prob = float(predict(sel))
            rows.append({"video": name, "modele": name_, "duree_s": round(duration, 1), "debut_s": start, "fin_s": start + WINDOW_S, "prob_violence": round(prob, 3)})
            print(f"{name} {start:5.1f}-{start + WINDOW_S:5.1f} s : {prob:.3f}", flush=True)
            start += STEP_S
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("écrit :", args.out)


if __name__ == "__main__":
    main()
