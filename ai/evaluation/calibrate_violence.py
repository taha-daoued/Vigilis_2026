"""Calibration par température des modèles de violence A (déployé) et B (réentraîné), à partir des probabilités DÉJÀ enregistrées.

Aucune vidéo n'est relue et aucun test n'est relancé : seuls les fichiers de résultats existants sont lus.
  - Ajustement de T : validation seulement (RLVS val 80 clips + AIRTLab val 50 clips, mêmes clips pour A et B).
  - Contrôle : application de T aux probabilités déjà enregistrées des tests verrouillés (RLVS 300, AIRTLab 70). Ce contrôle
    n'est utilisé pour aucun choix ; il vérifie seulement que l'effet observé sur la validation se retrouve sur des clips jamais vus.
Usage (depuis ai/) : python evaluation/calibrate_violence.py
"""
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from vigilis_ai.calibration import apply_temperature, brier, ece, fit_temperature, logit, nll, reliability_bins

ROOT = Path(__file__).resolve().parents[2]
DATA, AI = ROOT / "reports" / "data", ROOT / "ai" / "data"


def load(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return np.array([float(r["prob"]) for r in rows]), np.array([int(r["label"]) for r in rows])


def metrics(p, y):
    return {"n": int(len(y)), "nll": round(nll(p, y), 4), "brier": round(brier(p, y), 4), "ece": round(ece(p, y), 4),
            "auc": round(float(roc_auc_score(y, p)), 4)}


out, bins_rows = {}, []
for model in ("A", "B"):
    val = {"RLVS validation": load(DATA / f"rlvs_val_{model}_scores.csv"), "AIRTLab validation": load(DATA / f"airtlab_val_{model}_scores.csv")}
    test = {"RLVS test": load(AI / f"violence_test_resultats_{model}.csv"), "AIRTLab test": load(DATA / f"airtlab_test_{model}_scores.csv")}
    p_val = np.concatenate([p for p, _ in val.values()])
    y_val = np.concatenate([y for _, y in val.values()])
    t = fit_temperature(p_val, y_val)
    res = {"temperature": round(t, 3), "seuil_0_9_apres_calibration": round(float(apply_temperature([0.9], t)[0]), 3), "jeux": {}}
    for name, (p, y) in {"Validation (ajustement)": (p_val, y_val), **val, **test}.items():
        q = apply_temperature(p, t)
        before, after = metrics(p, y), metrics(q, y)
        assert before["auc"] == after["auc"], "la calibration ne doit pas changer le classement"
        res["jeux"][name] = {"avant": before, "apres": after}
        for label, probs in (("avant", p), ("apres", q)):
            for r in reliability_bins(probs, y, 10):
                bins_rows.append({"modele": model, "jeu": name, "etat": label, **r})
    out[model] = res
    print(f"Modèle {model} : T = {t:.2f}")
    for name, d in res["jeux"].items():
        print(f"  {name:26s} ECE {d['avant']['ece']:.3f} -> {d['apres']['ece']:.3f} | NLL {d['avant']['nll']:.3f} -> {d['apres']['nll']:.3f}"
              f" | Brier {d['avant']['brier']:.3f} -> {d['apres']['brier']:.3f}")

out["remarque"] = ("T ajusté sur la validation (130 clips). Les probabilités enregistrées sont arrondies à 3 ou 4 décimales et écrêtées "
                   "à 1e-4 avant le logit. Les jeux de test servent de contrôle seulement.")
json.dump(out, open(DATA / "calibration_violence.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
with open(DATA / "calibration_violence_bins.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(bins_rows[0]))
    w.writeheader()
    w.writerows(bins_rows)
print("écrit : reports/data/calibration_violence.json et calibration_violence_bins.csv")
