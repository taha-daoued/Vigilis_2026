"""Mesures image par image pour le feu et la fumée (sans torch ni ultralytics : testables seules).

Une image est « positive » pour une classe si elle contient au moins une boîte de cette classe dans la vérité terrain ;
le détecteur la déclare positive si sa meilleure confiance pour la classe atteint le seuil.
"""
import math
from pathlib import Path

CLASS_IDS = {"smoke": 0, "fire": 1}


def labels_of(image_path: str) -> set[int]:
    """Classes présentes dans le fichier d'annotations YOLO d'une image (…/images/x.jpg -> …/labels/x.txt)."""
    p = Path(str(image_path).replace("\\", "/").replace("/images/", "/labels/")).with_suffix(".txt")
    if not p.exists():
        return set()
    return {int(ln.split()[0]) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()}


def confusion(y: list[int], score: list[float], thr: float) -> dict:
    tp = sum(1 for t, s in zip(y, score) if t == 1 and s >= thr)
    fn = sum(1 for t, s in zip(y, score) if t == 1 and s < thr)
    fp = sum(1 for t, s in zip(y, score) if t == 0 and s >= thr)
    tn = sum(1 for t, s in zip(y, score) if t == 0 and s < thr)
    rec = tp / (tp + fn) if tp + fn else 0.0
    prec = tp / (tp + fp) if tp + fp else 0.0
    spec = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"thr": thr, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "recall": round(rec, 4), "precision": round(prec, 4),
            "specificity": round(spec, 4), "f1": round(f1, 4)}


def auc(y: list[int], score: list[float]) -> float:
    """Aire sous la courbe ROC (rang de Mann-Whitney, égalités à demi). NaN si une seule classe."""
    pos = [s for t, s in zip(y, score) if t == 1]
    neg = [s for t, s in zip(y, score) if t == 0]
    if not pos or not neg:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de Wilson à 95 % d'une proportion k/n."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def best_threshold_f1(y: list[int], score: list[float]) -> dict:
    """Seuil qui maximise le F1 parmi les scores observés : À APPELER SUR LA VALIDATION seulement."""
    best = None
    for thr in sorted(set(score)):
        m = confusion(y, score, thr)
        if best is None or m["f1"] > best["f1"]:
            best = m
    return best or confusion(y, score, 0.5)
