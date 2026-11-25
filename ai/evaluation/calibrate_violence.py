"""Calibration par température des modèles de violence A (déployé) et B (réentraîné), à partir des probabilités DÉJÀ enregistrées.

Aucune vidéo n'est relue et aucun test n'est relancé : seuls les fichiers de résultats existants sont lus.
  - Ajustement de T : validation seulement (RLVS val 80 clips + AIRTLab val 50 clips, mêmes clips pour A et B).
  - Seuil : étudié sur la validation seulement (brut et calibré, décisions comparées).
  - Contrôle sur les tests verrouillés (RLVS 300, AIRTLab 70) : application de T aux probabilités déjà enregistrées. Il est
    demandé de le garder, mais il n'est utilisé pour AUCUN choix (ni T, ni seuil) : il vérifie seulement que l'effet observé
    en validation se retrouve sur des clips jamais vus.
Usage (depuis ai/) : python evaluation/calibrate_violence.py
Sorties : reports/data/calibration_violence.json, calibration_violence_bins.csv, reports/figures/violence_calibration.png
"""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from vigilis_ai.calibration import apply_temperature, brier, ece, fit_temperature, nll, reliability_bins  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA, AI, FIG = ROOT / "reports" / "data", ROOT / "ai" / "data", ROOT / "reports" / "figures"
RAW_THRESHOLDS = (0.5, 0.7, 0.8, 0.9, 0.95)


def load(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return np.array([float(r["prob"]) for r in rows]), np.array([int(r["label"]) for r in rows])


def metrics(p, y):
    return {"n": int(len(y)), "nll": round(nll(p, y), 4), "brier": round(brier(p, y), 4), "ece": round(ece(p, y), 4),
            "auc": round(float(roc_auc_score(y, p)), 4)}


def decisions(p, y, threshold):
    """Rappel et spécificité à un seuil, avec les effectifs (vrais positifs, faux positifs...)."""
    pred = p >= threshold
    tp, fn = int((pred & (y == 1)).sum()), int((~pred & (y == 1)).sum())
    fp, tn = int((pred & (y == 0)).sum()), int((~pred & (y == 0)).sum())
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "rappel": round(tp / (tp + fn), 3) if tp + fn else None, "specificite": round(tn / (tn + fp), 3) if tn + fp else None}


out, bins_rows, store = {}, [], {}
for model in ("A", "B"):
    val = {"RLVS validation": load(DATA / f"rlvs_val_{model}_scores.csv"), "AIRTLab validation": load(DATA / f"airtlab_val_{model}_scores.csv")}
    test = {"RLVS test (contrôle)": load(AI / f"violence_test_resultats_{model}.csv"), "AIRTLab test (contrôle)": load(DATA / f"airtlab_test_{model}_scores.csv")}
    p_val = np.concatenate([p for p, _ in val.values()])
    y_val = np.concatenate([y for _, y in val.values()])
    t = fit_temperature(p_val, y_val)
    res = {"temperature": round(t, 3), "jeux": {}, "seuils_validation": []}
    for name, (p, y) in {"Validation poolée (ajustement)": (p_val, y_val), **val, **test}.items():
        q = apply_temperature(p, t)
        before, after = metrics(p, y), metrics(q, y)
        assert before["auc"] == after["auc"], "la calibration ne doit pas changer le classement"
        res["jeux"][name] = {"avant": before, "apres": after, "usage": "ajustement ou validation" if "contrôle" not in name else "contrôle seulement"}
        store[(model, name)] = (p, q, y)
        for label, probs in (("avant", p), ("apres", q)):
            for r in reliability_bins(probs, y, 10):
                bins_rows.append({"modele": model, "jeu": name, "etat": label, **r})
    # Seuils : même décision avant et après calibration (l'opération est strictement croissante) ; seul le nombre change.
    for raw_t in RAW_THRESHOLDS:
        cal_t = float(apply_temperature([raw_t], t)[0])
        row = {"seuil_brut": raw_t, "seuil_calibre_equivalent": round(cal_t, 3)}
        for name, (p, y) in val.items():
            d_raw, d_cal = decisions(p, y, raw_t), decisions(apply_temperature(p, t), y, cal_t - 1e-9)
            assert {k: d_raw[k] for k in ("tp", "fn", "fp", "tn")} == {k: d_cal[k] for k in ("tp", "fn", "fp", "tn")}, (model, name, raw_t)
            row[name] = d_raw
        res["seuils_validation"].append(row)
    out[model] = res
    print(f"Modèle {model} : T = {t:.2f}")
    for name, d in res["jeux"].items():
        print(f"  {name:32s} ECE {d['avant']['ece']:.3f} -> {d['apres']['ece']:.3f} | NLL {d['avant']['nll']:.3f} -> {d['apres']['nll']:.3f}"
              f" | Brier {d['avant']['brier']:.3f} -> {d['apres']['brier']:.3f}")
    print("  seuils (validation) brut -> calibré équivalent ; décisions identiques :")
    for r in res["seuils_validation"]:
        print(f"    {r['seuil_brut']:.2f} -> {r['seuil_calibre_equivalent']:.3f} | RLVS rappel {r['RLVS validation']['rappel']} spéc. {r['RLVS validation']['specificite']}"
              f" | AIRTLab rappel {r['AIRTLab validation']['rappel']} spéc. {r['AIRTLab validation']['specificite']}")

out["remarque"] = ("T ajusté sur la validation (130 clips). Les probabilités enregistrées sont arrondies à 3 ou 4 décimales et écrêtées "
                   "à 1e-4 avant le logit : des écarts de quelques millièmes d'ECE ne sont pas significatifs. Les jeux « contrôle » "
                   "sont des probabilités de test déjà enregistrées ; aucune vidéo n'a été relue et rien n'a été choisi dessus.")
json.dump(out, open(DATA / "calibration_violence.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
with open(DATA / "calibration_violence_bins.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(bins_rows[0]))
    w.writeheader()
    w.writerows(bins_rows)

# Courbes de fiabilité : ligne = modèle, colonnes = validation poolée puis AIRTLab (contrôle)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 130})
panels = ["Validation poolée (ajustement)", "AIRTLab validation", "AIRTLab test (contrôle)"]
fig, axes = plt.subplots(2, 3, figsize=(10.2, 6.4), sharex=True, sharey=True)
for r, model in enumerate(("A", "B")):
    for c, name in enumerate(panels):
        ax = axes[r][c]
        p, q, y = store[(model, name)]
        ax.plot([0, 1], [0, 1], color="#94a3b8", lw=1, ls="--")
        for probs, color, label in ((p, "#2563eb", "avant"), (q, "#ea580c", "après (T = %.2f)" % out[model]["temperature"])):
            rows = [b for b in reliability_bins(probs, y, 10) if b["n"] >= 3]
            ax.plot([b["confidence"] for b in rows], [b["frequency"] for b in rows], "o-", color=color, ms=4, lw=1.2,
                    label=f"{label}, ECE {ece(probs, y):.3f}")
        ax.set_title(f"Modèle {model} : {name}", fontsize=9)
        ax.legend(loc="upper left", fontsize=7, frameon=False)
        if r == 1:
            ax.set_xlabel("probabilité annoncée")
        if c == 0:
            ax.set_ylabel("fréquence réelle de violence")
fig.suptitle("Courbes de fiabilité des modèles de violence, avant et après la mise à l'échelle de température", fontsize=10, fontweight="bold")
fig.tight_layout()
FIG.mkdir(exist_ok=True)
fig.savefig(FIG / "violence_calibration.png")
print("écrit : calibration_violence.json, calibration_violence_bins.csv, violence_calibration.png")
