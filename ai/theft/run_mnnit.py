"""Test sur la base MNNIT (Shoplifting Dataset 2022, Ansari et Singh, CC BY 4.0, DOI 10.17632/r3yjf35hzr.1).

Tirage fixé avant l'essai : 30 vidéos par classe, graine 2026. Même seuil que scoring.py, aucun réglage.
Règle annoncée avant l'essai : intégrer seulement si au moins 70 % des vols sont repérés avec au plus 20 % de fausses alertes.

Usage : python theft/run_mnnit.py [--liste]   (--liste : montre le tirage et les durées, sans calculer)
"""
import argparse
import json
import random
import sys
from pathlib import Path

import cv2

AI = Path(__file__).resolve().parent.parent
DATA = AI / "data" / "vol_mnnit"
CLASSES = {"vol": "Shoplifting", "normal": "Normal"}
PER_CLASS, SEED = 30, 2026


def draw() -> list[tuple[str, Path]]:
    rng = random.Random(SEED)
    chosen = []
    for label, folder in CLASSES.items():
        files = sorted((DATA / "videos" / "Dataset" / folder).glob("*.mp4"), key=lambda p: p.name)
        chosen += [(label, p) for p in sorted(rng.sample(files, PER_CLASS), key=lambda p: p.name)]
    rng.shuffle(chosen)  # si le calcul est interrompu, les deux classes restent mélangées
    return chosen


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--liste", action="store_true")
    args = ap.parse_args()
    chosen = draw()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scoring import windows

    total_windows, seconds = 0, []
    for _, path in chosen:
        cap = cv2.VideoCapture(str(path))
        frames, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.release()
        total_windows += len(windows(frames, fps))
        seconds.append(frames / fps)
    print(f"{len(chosen)} vidéos, durée {min(seconds):.1f} à {max(seconds):.1f} s, {total_windows} fenêtres "
          f"(environ {total_windows * 19 / 60:.0f} min de calcul)")
    if args.liste:
        return
    import trial

    sys.argv = ["trial.py", "--sortie", str(DATA / "resultats.json")] + [f"{label}={path}" for label, path in chosen]
    trial.main()
    rows = json.loads((DATA / "resultats.json").read_text(encoding="utf-8"))
    for label in CLASSES:
        group = [r for r in rows if r["etiquette"] == label and "vol" in r]
        flagged = sum(r["vol"] for r in group)
        print(f"{label} : {flagged}/{len(group)} au-dessus du seuil")
    print("erreurs :", sum("erreur" in r for r in rows))


if __name__ == "__main__":
    main()
