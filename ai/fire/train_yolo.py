"""Entraînement du détecteur feu/fumée (YOLO, Ultralytics) sur D-Fire. Prévu pour Kaggle (GPU) ; testable en local avec --fraction.

Seuls `train` et `val` (listes train.txt et val.txt de make_split.py) sont lus : le test officiel n'est jamais demandé ici.
La graine, les arguments et les versions sont écrits dans config.json avec les résultats.

Exemples :
  python fire/train_yolo.py --data data/dfire/dfire.yaml --model yolo26n.pt --epochs 1 --fraction 0.01 --imgsz 320 --batch 8 --name essai
  Kaggle : voir fire/kaggle_incendie.ipynb
"""
import argparse
import json
import platform
import time
from pathlib import Path

SEED = 2026


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="dfire.yaml produit par make_split.py")
    ap.add_argument("--model", default="yolo26n.pt", help="poids de départ (détection générale pré-entraînée)")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--patience", type=int, default=10, help="arrêt anticipé sur la validation")
    ap.add_argument("--fraction", type=float, default=1.0, help="part du jeu d'entraînement utilisée (essais rapides)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--device", default=None, help="0 pour le GPU, cpu sinon (défaut : choix automatique)")
    ap.add_argument("--project", default="runs/fire")
    ap.add_argument("--name", default="yolo_n")
    a = ap.parse_args()

    import torch
    import ultralytics
    from ultralytics import YOLO

    a.project = str(Path(a.project).resolve())  # chemin absolu : sinon Ultralytics range les sorties sous runs/detect/
    out = Path(a.project) / a.name
    t0 = time.time()
    model = YOLO(a.model)
    model.train(data=a.data, epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, patience=a.patience, fraction=a.fraction,
                workers=a.workers, device=a.device, project=a.project, name=a.name, exist_ok=True, seed=SEED,
                deterministic=True, plots=False, verbose=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config_vigilis.json").write_text(json.dumps({
        "args": vars(a), "seed": SEED, "ultralytics": ultralytics.__version__, "torch": torch.__version__,
        "python": platform.python_version(), "cuda": torch.cuda.is_available(), "duree_s": round(time.time() - t0)},
        indent=2, ensure_ascii=False), encoding="utf-8")
    print("terminé :", out)


if __name__ == "__main__":
    main()
