"""Évaluation d'un modèle sur AIRTLab (split défini par make_airtlab_split.py), seuil 0,5 fixé d'avance.

--split val  : libre (sert à comparer et choisir).
--split test : UNE SEULE FOIS par modèle (fichier-témoin data/airtlab/test_done_<étiquette>.json ; --force réservé aux bugs
               techniques, à dire dans le rapport). Ne jamais régler quoi que ce soit après avoir vu le test.

Usage : python violence/eval_airtlab.py models/videomae_best.pt --tag A --split val
"""
import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from infer import load_model, read_clip, violence_probability  # noqa: E402

THRESHOLD = 0.5


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    pred = p >= THRESHOLD
    tp, fp = int(((y == 1) & pred).sum()), int(((y == 0) & pred).sum())
    fn, tn = int(((y == 1) & ~pred).sum()), int(((y == 0) & ~pred).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    pos, neg = p[y == 1], p[y == 0]  # AUC = probabilité qu'un clip violent ait un score plus élevé qu'un normal
    auc = float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg])) if len(pos) and len(neg) else float("nan")
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": round(prec, 4), "recall": round(rec, 4),
            "specificity": round(tn / (tn + fp), 4) if tn + fp else None, "f1": round(f1, 4), "auc": round(auc, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--split", default="val", choices=("val", "test"))
    ap.add_argument("--root", default="data/airtlab/violence-detection-dataset")
    ap.add_argument("--out", default="../reports/data")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    mark = root.parent / f"test_done_{a.tag}.json"
    if a.split == "test" and mark.exists() and not a.force:
        sys.exit(f"Le test AIRTLab a déjà été mesuré pour « {a.tag} » ({mark}). Refus de recommencer.")
    rows = [r for r in csv.DictReader(open(HERE / "airtlab_split.csv", encoding="utf-8")) if r["split"] == a.split]
    model = load_model(a.weights)
    res, t0 = [], time.time()
    for i, r in enumerate(rows):
        p = violence_probability(model, read_clip(str(root / r["path"])))
        res.append({**r, "prob": round(p, 4)})
        if i % 10 == 0:
            print(f"{i}/{len(rows)}", flush=True)
    y, p = [int(r["label"]) for r in res], [r["prob"] for r in res]
    summary = {"tag": a.tag, "split": a.split, "weights": a.weights, "threshold": THRESHOLD, "n": len(res),
               "all": metrics(y, p), "seconds": round(time.time() - t0)}
    for cam in ("cam1", "cam2"):
        ids = [i for i, r in enumerate(res) if r["cam"] == cam]
        summary[cam] = metrics([y[i] for i in ids], [p[i] for i in ids])
    by_action = defaultdict(list)  # rappel par type d'action violente / taux de fausse alerte par type de négatif
    for r in res:
        for act in r["actions"].split(","):
            by_action[(int(r["label"]), act.strip())].append(r["prob"] >= THRESHOLD)
    summary["par_action"] = {f"{'violent' if l else 'non-violent'}:{act}": {"n": len(v), "detectes_ou_alertes": int(sum(v))}
                             for (l, act), v in sorted(by_action.items())}
    out.mkdir(parents=True, exist_ok=True)
    stem = f"airtlab_{a.split}_{a.tag}"
    (out / f"{stem}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(out / f"{stem}_scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0].keys()))
        w.writeheader()
        w.writerows(res)
    if a.split == "test":
        mark.write_text(json.dumps({"tag": a.tag, "date": time.strftime("%Y-%m-%d %H:%M")}), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("n", "all")}, indent=2))


if __name__ == "__main__":
    main()
