"""Seuil du modèle B : étude sur la validation seulement, puis UNE application du seuil retenu aux sorties de test DÉJÀ enregistrées.

Aucune vidéo n'est relue. Le seuil 0,9 a été recommandé sur la validation le 22/11/2026 (docs/EVALUATION_VIOLENCE.md), avant toute application à
un test ; il est ici déclaré à l'avance (PRE_DECLARED) et NON ajusté après avoir vu les résultats de test.
  1. Validation (RLVS val 80 + AIRTLab val 50) : balayage du seuil, critère = moyenne sur les deux sources de (rappel + spécificité - 1).
  2. Test (sorties stockées de B) : rappel et spécificité au seuil 0,9, intervalles de confiance à 95 % par bootstrap
     (AIRTLab : par événement, les deux caméras d'un événement restent ensemble ; RLVS : par clip), comparés à A au seuil 0,5.
Usage (depuis ai/) : python evaluation/violence_threshold_b.py      Sortie : reports/data/violence_threshold_B.json
"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA, AI = ROOT / "reports" / "data", ROOT / "ai" / "data"
PRE_DECLARED = 0.9
GRID = [round(t, 2) for t in np.arange(0.05, 1.0, 0.05)]
N_BOOT = 2000


def load(path: Path, group_col: str | None = None):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    p = np.array([float(r["prob"]) for r in rows])
    y = np.array([int(r["label"]) for r in rows])
    g = np.array([r[group_col] for r in rows]) if group_col else np.arange(len(rows)).astype(str)
    return p, y, g


def rates(p, y, thr):
    pred = p >= thr
    pos, neg = (y == 1).sum(), (y == 0).sum()
    return (pred & (y == 1)).sum() / pos if pos else np.nan, (~pred & (y == 0)).sum() / neg if neg else np.nan


def boot_ci(p, y, g, thr, seed=2026):
    """IC95 du rappel et de la spécificité, en rééchantillonnant les groupes (événements) avec remise."""
    rng = np.random.default_rng(seed)
    groups = np.unique(g)
    idx = {k: np.where(g == k)[0] for k in groups}
    rec, spec = [], []
    for _ in range(N_BOOT):
        pick = np.concatenate([idx[k] for k in rng.choice(groups, len(groups))])
        r, s = rates(p[pick], y[pick], thr)
        rec.append(r)
        spec.append(s)
    f = lambda v: [round(float(np.nanpercentile(v, 2.5)), 3), round(float(np.nanpercentile(v, 97.5)), 3)]
    return f(rec), f(spec)


val = {"RLVS val": load(DATA / "rlvs_val_B_scores.csv"), "AIRTLab val": load(DATA / "airtlab_val_B_scores.csv", "event")}
scan = []
for thr in GRID:
    row = {"seuil": thr}
    js = []
    for name, (p, y, _) in val.items():
        r, s = rates(p, y, thr)
        row[name] = {"rappel": round(float(r), 3), "specificite": round(float(s), 3)}
        js.append(r + s - 1)
    row["youden_moyen"] = round(float(np.mean(js)), 3)
    scan.append(row)
best = max(scan, key=lambda r: (r["youden_moyen"], -abs(r["seuil"] - 0.5)))
print("Validation, modèle B (critère : moyenne sur les deux sources de rappel + spécificité - 1)")
for r in scan:
    mark = "  <- meilleur" if r is best else ("  <- seuil déclaré" if r["seuil"] == PRE_DECLARED else "")
    print(f"  seuil {r['seuil']:.2f} : RLVS {r['RLVS val']['rappel']:.3f}/{r['RLVS val']['specificite']:.3f}"
          f" | AIRTLab {r['AIRTLab val']['rappel']:.3f}/{r['AIRTLab val']['specificite']:.3f} | J {r['youden_moyen']:.3f}{mark}")

res = {"seuil_declare_a_l_avance": PRE_DECLARED, "meilleur_seuil_validation": best["seuil"], "balayage_validation": scan, "test_sorties_stockees": {}}
tests = {
    "AIRTLab test (70 clips, 35 événements)": ("B", load(DATA / "airtlab_test_B_scores.csv", "event"), PRE_DECLARED),
    "RLVS test (300 clips)": ("B", load(AI / "violence_test_resultats_B.csv"), PRE_DECLARED),
}
refs = {
    "AIRTLab test (70 clips, 35 événements)": load(DATA / "airtlab_test_A_scores.csv", "event"),
    "RLVS test (300 clips)": load(AI / "violence_test_resultats_A.csv"),
}
print("\nTest (sorties stockées, aucune vidéo relue), seuil B déclaré à l'avance = %.2f ; référence A au seuil 0,5" % PRE_DECLARED)
for name, (_, (p, y, g), thr) in tests.items():
    r, s = rates(p, y, thr)
    r_ci, s_ci = boot_ci(p, y, g, thr)
    pa, ya, ga = refs[name]
    ra, sa = rates(pa, ya, 0.5)
    ra_ci, sa_ci = boot_ci(pa, ya, ga, 0.5)
    r05, s05 = rates(p, y, 0.5)
    res["test_sorties_stockees"][name] = {
        "B_seuil_0_9": {"rappel": round(float(r), 3), "rappel_IC95": r_ci, "specificite": round(float(s), 3), "specificite_IC95": s_ci},
        "B_seuil_0_5_pour_memoire": {"rappel": round(float(r05), 3), "specificite": round(float(s05), 3)},
        "A_seuil_0_5": {"rappel": round(float(ra), 3), "rappel_IC95": ra_ci, "specificite": round(float(sa), 3), "specificite_IC95": sa_ci}}
    print(f"  {name}\n    B à {thr}: rappel {r:.3f} {r_ci}, spécificité {s:.3f} {s_ci}\n    B à 0,5  : rappel {r05:.3f}, spécificité {s05:.3f}"
          f"\n    A à 0,5  : rappel {ra:.3f} {ra_ci}, spécificité {sa:.3f} {sa_ci}")
def paired_diff_ci(pb, pa, y, g, thr_b, thr_a, seed=2026):
    """IC95 de (B au seuil thr_b) - (A au seuil thr_a), mêmes clips, mêmes rééchantillons (bootstrap par groupe)."""
    rng = np.random.default_rng(seed)
    groups = np.unique(g)
    idx = {k: np.where(g == k)[0] for k in groups}
    d_rec, d_spec = [], []
    for _ in range(N_BOOT):
        pick = np.concatenate([idx[k] for k in rng.choice(groups, len(groups))])
        rb, sb = rates(pb[pick], y[pick], thr_b)
        ra, sa = rates(pa[pick], y[pick], thr_a)
        d_rec.append(rb - ra)
        d_spec.append(sb - sa)
    f = lambda v: [round(float(np.nanpercentile(v, 2.5)), 3), round(float(np.nanpercentile(v, 97.5)), 3)]
    return f(d_rec), f(d_spec)


print("\nDifférence appariée B (seuil 0,9) - A (seuil 0,5), bootstrap par groupe, mêmes clips")
for name in tests:
    pb, yb, gb = tests[name][1]
    pa, ya, _ = refs[name]
    assert (yb == ya).all(), "A et B doivent porter sur les mêmes clips dans le même ordre"
    d_rec, d_spec = paired_diff_ci(pb, pa, yb, gb, PRE_DECLARED, 0.5)
    rb, sb = rates(pb, yb, PRE_DECLARED)
    ra, sa = rates(pa, ya, 0.5)
    res["test_sorties_stockees"][name]["difference_B09_moins_A05"] = {
        "rappel": round(float(rb - ra), 3), "rappel_IC95": d_rec, "specificite": round(float(sb - sa), 3), "specificite_IC95": d_spec}
    print(f"  {name}: rappel {rb - ra:+.3f} {d_rec}, spécificité {sb - sa:+.3f} {d_spec}")

res["remarque"] = ("Le seuil 0,9 a été déclaré à l'avance (recommandation de validation du 22/11/2026). Les sorties de test de B avaient déjà été lues "
                   "une fois (seuil 0,5) ; c'est la première application du seuil 0,9 à ces sorties, sans aucun ajustement ensuite.")
json.dump(res, open(DATA / "violence_threshold_B.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("\nécrit : reports/data/violence_threshold_B.json")
