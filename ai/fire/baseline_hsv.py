"""Référence simple pour le FEU : règle de couleur (flammes = pixels vifs, chauds, saturés), sans apprentissage profond.

Score d'une image = part des pixels qui ressemblent à une flamme (teinte rouge-orangé-jaune, saturation et luminosité élevées).
Une image est « feu » si ce score dépasse un seuil choisi sur la VALIDATION. Ne détecte pas la fumée (pas de règle de couleur fiable).
Sert de point de comparaison au détecteur YOLO, comme la baseline de mouvement pour la violence.

Usage (depuis ai/) : python fire/baseline_hsv.py data/dfire --split val
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import fire_metrics as M  # noqa: E402


def fire_color_score(bgr: np.ndarray) -> float:
    """Part des pixels de couleur flamme : teinte 0-35 (rouge à jaune), saturation > 120, luminosité > 180 (échelle OpenCV)."""
    small = cv2.resize(bgr, (160, 120))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    mask = (h <= 35) & (s > 120) & (v > 180)
    return float(mask.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--split", choices=["val", "test"], default="val")
    ap.add_argument("--out", default="../reports/data")
    a = ap.parse_args()
    if a.split == "test":
        raise SystemExit("Refus : le seuil de la référence se choisit sur la validation ; le test sera lu une seule fois, par eval_dfire.py.")
    root = Path(a.root)
    paths = [p for p in (root / f"{a.split}.txt").read_text(encoding="utf-8").split("\n") if p.strip()]
    y, score = [], []
    for p in paths:
        img = cv2.imread(p)
        if img is None:
            continue
        y.append(int(M.CLASS_IDS["fire"] in M.labels_of(p)))
        score.append(fire_color_score(img))
    best = M.best_threshold_f1(y, score)
    res = {"split": a.split, "n": len(y), "positives_feu": sum(y), "auc": round(M.auc(y, score), 4), "meilleur_seuil_f1": best,
           "note": "règle de couleur, feu seulement ; seuil choisi sur cette validation (optimiste)"}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"dfire_baseline_hsv_{a.split}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(out / f"dfire_baseline_hsv_{a.split}_scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["path", "has_fire", "score"])
        w.writerows(zip(paths, y, [round(s, 5) for s in score]))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
