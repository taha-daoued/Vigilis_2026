"""Métriques de la détection de violence sur le jeu de TEST verrouillé de RLVS (300 vidéos : 150 violentes, 150 normales).

À partir des probabilités déjà mesurées (aucun nouveau calcul du modèle) : matrice de confusion, précision, rappel, F1,
spécificité, AUC (ROC et précision-rappel), intervalles de confiance (bootstrap), balayage de seuil, comparaison avec la
baseline de mouvement. Écrit reports/data/violence_summary.json et violence_thresholds.csv, violence_scores.csv.
Le seuil de décision reste 0,5 (fixé avant la mesure) : le balayage sert à COMPRENDRE le modèle, pas à le régler sur le test.
Usage (depuis ai/) : python evaluation/metrics_violence.py
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, "violence")
OUT = Path("../reports/data")
RNG = np.random.default_rng(2026)


def confusion(y, pred):
    tp, fp = int(((pred == 1) & (y == 1)).sum()), int(((pred == 1) & (y == 0)).sum())
    fn, tn = int(((pred == 0) & (y == 1)).sum()), int(((pred == 0) & (y == 0)).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": p, "rappel": r,
            "specificite": tn / (tn + fp) if tn + fp else 0.0, "exactitude": (tp + tn) / len(y),
            "F1": 2 * p * r / (p + r) if p + r else 0.0}


def bootstrap_ci(y, prob, thr=0.5, n=2000):
    keys = ("precision", "rappel", "specificite", "F1")
    vals = {k: [] for k in keys}
    for _ in range(n):
        i = RNG.integers(0, len(y), len(y))
        m = confusion(y[i], (prob[i] >= thr).astype(int))
        for k in keys:
            vals[k].append(m[k])
    return {k: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] for k, v in vals.items()}


def analyse(y, prob, name):
    pred = (prob >= 0.5).astype(int)
    m = confusion(y, pred)
    res = {"modele": name, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()},
           "AUC_ROC": round(float(roc_auc_score(y, prob)), 4), "AUC_PR": round(float(average_precision_score(y, prob)), 4),
           "IC95_bootstrap": bootstrap_ci(y, prob), "Brier": round(float(np.mean((prob - y) ** 2)), 4)}
    sweep = []
    for thr in np.round(np.arange(0.05, 1.0, 0.05), 2):
        c = confusion(y, (prob >= thr).astype(int))
        sweep.append({"modele": name, "seuil": float(thr), **{k: round(v, 4) if isinstance(v, float) else v for k, v in c.items()}})
    return res, sweep


def clip_hours(rel_names):
    """Durée totale des clips normaux évalués (pour rapporter les fausses alertes par heure de vidéo)."""
    total = 0.0
    for rel in rel_names:
        p = Path("data/rlvs/clips_test") / rel.replace("/", "_")
        cap = cv2.VideoCapture(str(p))
        total += cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30.0)
        cap.release()
    return total / 3600


def baseline_probs():
    """Refait la baseline (mêmes données, même graine) pour récupérer ses probabilités sur le test."""
    from baseline import candidates, load
    X, y, s = load()
    model = candidates()["gradient_boosting"].fit(X[s == "train"], y[s == "train"])
    return model.predict_proba(X[s == "test"])[:, 1]


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open("data/violence_test_resultats.csv", encoding="utf-8")))
    y = np.array([int(r["label"]) for r in rows])
    vm = np.array([float(r["prob"]) for r in rows])
    res_v, sweep_v = analyse(y, vm, "VideoMAE affiné")
    neg = [r["video"] for r in rows if r["label"] == "0"]
    hours = clip_hours(neg)
    res_v["heures_normales"] = round(hours, 3)
    res_v["fausses_alertes_par_heure_de_clips"] = round(res_v["FP"] / hours, 1)
    # même ordre que split.csv pour la baseline (lignes « test », même séquence que le fichier d'évaluation)
    split = [r for r in csv.DictReader(open("violence/split.csv", encoding="utf-8")) if r["split"] == "test"]
    order = {r["path"].split("Real Life Violence Dataset/")[1]: i for i, r in enumerate(split)}
    bp = baseline_probs()
    bp_aligned = np.array([bp[order[r["video"]]] for r in rows])
    res_b, sweep_b = analyse(y, bp_aligned, "Baseline mouvement")
    res_b["heures_normales"] = round(hours, 3)
    res_b["fausses_alertes_par_heure_de_clips"] = round(res_b["FP"] / hours, 1)
    (OUT / "violence_summary.json").write_text(json.dumps({"VideoMAE": res_v, "baseline": res_b}, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(OUT / "violence_thresholds.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sweep_v[0]))
        w.writeheader()
        w.writerows(sweep_v + sweep_b)
    with open(OUT / "violence_scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "label", "prob_videomae", "prob_baseline"])
        for r, b in zip(rows, bp_aligned):
            w.writerow([r["video"], r["label"], r["prob"], round(float(b), 4)])
    for r in (res_v, res_b):
        print(r["modele"], {k: r[k] for k in ("TP", "FP", "FN", "TN", "precision", "rappel", "F1", "AUC_ROC", "AUC_PR", "fausses_alertes_par_heure_de_clips")})
        print("  IC95", r["IC95_bootstrap"])
