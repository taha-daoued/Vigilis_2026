"""Métriques de la détection de chute (règles sur la pose) sur GMDCSA24 : matrice de confusion, précision, rappel, F1,
spécificité, fausses alertes par heure de vidéo normale, délai, pour plusieurs configurations.

Réutilise le cache de pose (aucun calcul de pose) : les règles actuelles (`FallDetector`, suivi de secours inclus) sont rejouées.
Écrit reports/data/fall_metrics.csv (une ligne par vidéo et configuration) et fall_summary.json.
Usage (depuis ai/) : python evaluation/metrics_fall.py
"""
import csv
import json
import math
from collections import Counter
from dataclasses import replace
from pathlib import Path

import cv2

from vigilis_ai.evaluate import VIDEO_EXT, detect, expected_for, extract, load_manifest
from vigilis_ai.fall import FallParams, tuned_params

ROOT = Path("data/gmdcsa24_eval")
OUT = Path("../reports/data")
CONFIGS = {  # nom : (paramètres, rôle)
    "defaut_5s (direct actuel)": (FallParams(confirm_s=5.0), "direct"),
    "regle_2s": (FallParams(confirm_s=2.0), "jeu"),
    "fige_2s (jeu public)": (tuned_params(confirm_s=2.0), "jeu"),
    "fige_5s": (tuned_params(confirm_s=5.0), "direct"),
}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def duration_s(path: Path) -> float:
    cap = cv2.VideoCapture(str(path))
    n, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.release()
    return n / fps


def run(split: str):
    folder = ROOT / split
    manifest = load_manifest(folder)
    videos = sorted(p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXT)
    cached = {v: extract(v, lambda: None, folder / "pose_cache") for v in videos}
    durations = {v: duration_s(v) for v in videos}
    rows = []
    for name, (prm, _) in CONFIGS.items():
        for v in videos:
            frames, size = cached[v]
            events, valid, total = detect(frames, size, prm)
            exp = expected_for(v.stem, manifest)
            rows.append({"split": split, "config": name, "video": v.name, "expected": exp, "alerts": len(events),
                         "first_alert_s": round(events[0].t, 2) if events else "",
                         "lying_before_alert_s": round(events[0].immobile_s, 2) if events else "",
                         "duration_s": round(durations[v], 2), "visible": f"{valid}/{total}"})
    return rows


def summarize(rows):
    out = {}
    for split in ("dev", "final"):
        for cfg in CONFIGS:
            sub = [r for r in rows if r["split"] == split and r["config"] == cfg]
            pos = [r for r in sub if r["expected"] == "alerte"]
            neg = [r for r in sub if r["expected"] == "aucune"]
            tp = sum(r["alerts"] >= 1 for r in pos)
            fn = len(pos) - tp
            fp = sum(r["alerts"] >= 1 for r in neg)
            tn = len(neg) - fp
            prec = tp / (tp + fp) if tp + fp else 0.0
            rec = tp / len(pos) if pos else 0.0
            f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
            neg_h = sum(r["duration_s"] for r in neg) / 3600
            delays = sorted(float(r["lying_before_alert_s"]) for r in pos if r["alerts"] >= 1)
            out[f"{split}|{cfg}"] = {
                "n_chutes": len(pos), "n_normales": len(neg), "TP": tp, "FN": fn, "FP": fp, "TN": tn,
                "precision": round(prec, 3), "rappel": round(rec, 3), "rappel_IC95": [round(x, 3) for x in wilson(tp, len(pos))],
                "specificite": round(tn / len(neg), 3) if neg else None, "F1": round(f1, 3),
                "fausses_alertes_par_heure": round(fp / neg_h, 1) if neg_h else None, "heures_normales": round(neg_h, 3),
                "delai_median_s": round(delays[len(delays) // 2], 1) if delays else None,
                "delai_max_s": round(delays[-1], 1) if delays else None,
            }
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = run("dev") + run("final")
    with open(OUT / "fall_metrics.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = summarize(rows)
    (OUT / "fall_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    for k, v in summary.items():
        print(k, {a: v[a] for a in ("TP", "FN", "FP", "TN", "precision", "rappel", "F1", "fausses_alertes_par_heure", "delai_median_s")})
