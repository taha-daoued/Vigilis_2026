"""Étape 6 : classifieur de chute sur séquences de points. Protocole déclaré avant les résultats : docs/PROTOCOLE_CHUTE_APPRISE.md.

Sous-commandes (depuis ai/) :
  python evaluation/fall_learned.py loso    # validation par sujet (sujets 1-3, leave-one-subject-out) ; écrit la décision
  python evaluation/fall_learned.py final   # UNE lecture du sujet 4, seulement si `loso` l'autorise (fichier de décision + marqueur)
Seules des poses en cache (points du corps) sont lues ; rien d'autre que des nombres n'est écrit.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "ai"
EVAL = AI / "data/gmdcsa24_eval"
OUT = ROOT / "reports" / "data"
DECISION = OUT / "fall_learned_decision.json"
FINAL_DONE = EVAL / "final_learned_done.json"
WIN_S, STEP_S, MIN_FRAMES, KP_CONF = 3.0, 0.5, 5, 0.3
RULES_TP, RULES_N_POS, RULES_FP, RULES_N_NEG = 34, 62, 1, 61      # règles actuelles sur les sujets 1-3 (docs/EVALUATION_CHUTE.md)
MIN_EXTRA = 6                                                       # chutes de plus exigées pour retenir le classifieur
N_BOOT, SEED, MAX_FP = 2000, 2026, 1


# ------------------------------------------------------------------------------ lecture des poses
def load_pose(path):
    """Séquence (t, points (17,3)) d'une personne par image : la plus grande si plusieurs lignes ont le même instant."""
    by_t = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            k = np.array([[float(r[f"k{i}x"]), float(r[f"k{i}y"]), float(r[f"k{i}c"])] for i in range(17)])
            ok = k[:, 2] > KP_CONF
            ext = (k[ok, 1].max() - k[ok, 1].min()) if ok.sum() >= 2 else 0.0
            t = float(r["t"])
            if t not in by_t or ext > by_t[t][0]:
                by_t[t] = (ext, k)
    ts = sorted(by_t)
    return np.array(ts), [by_t[t][1] for t in ts]


def frame_feats(k):
    """(aspect largeur/hauteur, angle du tronc en degrés, centre y, hauteur) d'une personne ; NaN si trop peu de points fiables."""
    ok = k[:, 2] > KP_CONF
    if ok.sum() < 4:
        return np.array([np.nan] * 4)
    xs, ys = k[ok, 0], k[ok, 1]
    h, w = ys.max() - ys.min(), xs.max() - xs.min()
    asp, cy = (w / h if h > 1 else np.nan), (ys.max() + ys.min()) / 2
    sh = [k[i] for i in (5, 6) if k[i, 2] > KP_CONF]
    hp = [k[i] for i in (11, 12) if k[i, 2] > KP_CONF]
    if sh and hp:
        s, p = np.mean(sh, axis=0), np.mean(hp, axis=0)
        ang = np.degrees(np.arctan2(abs(s[0] - p[0]), abs(s[1] - p[1]) + 1e-9))
    else:
        ang = np.nan
    return np.array([asp, ang, cy, h])


def window_vector(ts, ks, end):
    sel = [i for i, t in enumerate(ts) if end - WIN_S < t <= end]
    if len(sel) < MIN_FRAMES:
        return None
    F = np.array([frame_feats(ks[i]) for i in sel])
    if np.isnan(F[:, 3]).all():
        return None
    asp, ang, cy, h = F.T
    href = np.nanmax(h)
    nanm = lambda v, fn: float(fn(v)) if np.isfinite(v).any() else np.nan
    first = lambda v, n=3: nanm(v[:n], np.nanmedian)
    last = lambda v, n=3: nanm(v[-n:], np.nanmedian)
    cyn = (cy - first(cy)) / href
    t_sel = ts[sel]
    vy = np.diff(cy) / np.maximum(1e-3, np.diff(t_sel)) / href
    mot = []
    for a, b, ta, tb in zip(sel[:-1], sel[1:], ts[sel[:-1]], ts[sel[1:]]):
        if tb > end - 1.0:
            m = (ks[a][:, 2] > KP_CONF) & (ks[b][:, 2] > KP_CONF)
            if m.sum() >= 4:
                mot.append(np.linalg.norm(ks[b][m, :2] - ks[a][m, :2], axis=1).mean() / href)
    vis = np.mean([(ks[i][:, 2] > KP_CONF).mean() for i in sel])
    return np.array([
        first(asp), last(asp), nanm(asp, np.nanmin), nanm(asp, np.nanmax), nanm(asp, np.nanmean),
        first(ang), last(ang), nanm(ang, np.nanmin), nanm(ang, np.nanmax), nanm(ang, np.nanmean),
        last(cyn), nanm(cyn, np.nanmax), nanm(cyn, np.nanmin),
        last(h) / first(h) if first(h) > 0 else np.nan, last(h) / href,
        nanm(vy, np.nanmax) if len(vy) else np.nan, nanm(vy, np.nanmin) if len(vy) else np.nan,
        float(np.mean(mot)) if mot else np.nan, vis, len(sel) / (WIN_S * 5.0)])


def video_windows(path, fall_start):
    """Liste de (fin, vecteur, étiquette) ; étiquette 1 positive, 0 négative, -1 ignorée à l'entraînement."""
    ts, ks = load_pose(path)
    dur = float(ts[-1])
    ends = list(np.arange(WIN_S, dur + 1e-6, STEP_S))
    if not ends or ends[-1] < dur - 1e-6:
        ends.append(dur)
    out = []
    for e in ends:
        v = window_vector(ts, ks, e)
        if v is None:
            continue
        if fall_start is None:
            lab = 0
        elif fall_start + 1.0 <= e <= fall_start + 3.0:
            lab = 1
        elif e < fall_start:
            lab = 0
        else:
            lab = -1
        out.append((e, v, lab))
    return out, dur


def load_set(folder):
    items = []
    with open(folder / "labels.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            pos = r["expected"].strip().lower() == "alerte"
            stem = Path(r["file"]).stem
            ts, _ = load_pose(folder / "pose_cache" / f"{stem}.csv")
            fs = (float(ts[-1]) - float(r["after_fall_s"])) if pos else None
            wins, dur = video_windows(folder / "pose_cache" / f"{stem}.csv", fs)
            items.append({"name": stem, "subject": stem.split("_")[0], "pos": pos, "windows": wins})
    return items


# ------------------------------------------------------------------------------ modèles et évaluation
def make_model(kind):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "RF":
        return make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(n_estimators=200, max_depth=4, class_weight="balanced", random_state=SEED))
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000))


def train(kind, items):
    X = np.array([v for it in items for _, v, lab in it["windows"] if lab >= 0])
    y = np.array([lab for it in items for _, v, lab in it["windows"] if lab >= 0])
    return make_model(kind).fit(X, y), len(y), int(y.sum())


def video_score(model, it):
    if not it["windows"]:
        return 0.0
    p = model.predict_proba(np.array([v for _, v, _ in it["windows"]]))[:, 1]
    return float(max(min(p[i], p[i + 1]) for i in range(len(p) - 1))) if len(p) > 1 else float(p[0])


def auc(s, y):
    pos, neg = s[y == 1], s[y == 0]
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


def operating_point(s, y, max_fp=MAX_FP):
    """Plus petit seuil (parmi les scores) donnant au plus max_fp fausses alertes parmi les normales."""
    for thr in sorted(set(s.tolist()) | {1.0 + 1e-9}):
        if ((s >= thr) & (y == 0)).sum() <= max_fp:
            return float(thr)
    return 1.0 + 1e-9


def bootstrap(s, y, thr):
    rng = np.random.default_rng(SEED)
    n = len(y)
    tpr, a = [], []
    for _ in range(N_BOOT):
        i = rng.integers(0, n, n)
        if (y[i] == 1).sum() == 0 or (y[i] == 0).sum() == 0:
            continue
        tpr.append(((s[i] >= thr) & (y[i] == 1)).sum() / (y[i] == 1).sum())
        a.append(auc(s[i], y[i]))
    f = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    return f(tpr), f(a)


def cmd_loso():
    items = load_set(EVAL / "dev")
    subjects = sorted({it["subject"] for it in items})
    y = np.array([int(it["pos"]) for it in items])
    res = {}
    for kind in ("RF", "LR"):
        s = np.zeros(len(items))
        for sub in subjects:
            tr = [it for it in items if it["subject"] != sub]
            model, _, _ = train(kind, tr)
            for i, it in enumerate(items):
                if it["subject"] == sub:
                    s[i] = video_score(model, it)
        thr = operating_point(s, y)
        tp, fp = int(((s >= thr) & (y == 1)).sum()), int(((s >= thr) & (y == 0)).sum())
        ci_tpr, ci_auc = bootstrap(s, y, thr)
        per_subject = {sub: {"tp": int(((s >= thr) & (y == 1) & np.array([it["subject"] == sub for it in items])).sum()),
                             "n_pos": int(((y == 1) & np.array([it["subject"] == sub for it in items])).sum())} for sub in subjects}
        res[kind] = {"threshold": round(thr, 4), "tp": tp, "n_pos": int(y.sum()), "fp": fp, "n_neg": int((y == 0).sum()), "tpr": round(tp / y.sum(), 3),
                     "tpr_ci95": ci_tpr, "auc": round(auc(s, y), 3), "auc_ci95": ci_auc, "per_subject": per_subject}
        print(kind, json.dumps(res[kind], ensure_ascii=False))
    best = max(res, key=lambda k: (res[k]["tp"], res[k]["auc"]))
    extra = res[best]["tp"] - RULES_TP
    allowed = extra >= MIN_EXTRA
    out = {"rules": {"tp": RULES_TP, "n_pos": RULES_N_POS, "fp": RULES_FP, "n_neg": RULES_N_NEG}, "candidates": res, "best": best,
           "extra_falls_vs_rules": int(extra), "min_extra_required": MIN_EXTRA, "subject4_read_allowed": bool(allowed),
           "n_windows_train_all": int(sum(1 for it in items for _, _, l in it["windows"] if l >= 0))}
    DECISION.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"meilleur : {best} ; chutes en plus par rapport aux règles : {extra:+d} (exigé : {MIN_EXTRA}) -> sujet 4 {'AUTORISÉ' if allowed else 'NON autorisé'}")


def cmd_final():
    dec = json.loads(DECISION.read_text(encoding="utf-8"))
    if not dec["subject4_read_allowed"]:
        raise SystemExit("La validation par sujet n'autorise pas la lecture du sujet 4 : rien n'est lu.")
    if FINAL_DONE.exists():
        raise SystemExit("Le sujet 4 a déjà été lu pour le classifieur : une seule lecture est permise.")
    kind, thr = dec["best"], dec["candidates"][dec["best"]]["threshold"]
    dev, final = load_set(EVAL / "dev"), load_set(EVAL / "final")
    model, _, _ = train(kind, dev)
    FINAL_DONE.write_text(json.dumps({"kind": kind, "threshold": thr}), encoding="utf-8")   # marqueur posé AVANT de calculer : une seule lecture
    s = np.array([video_score(model, it) for it in final])
    y = np.array([int(it["pos"]) for it in final])
    tp, fp = int(((s >= thr) & (y == 1)).sum()), int(((s >= thr) & (y == 0)).sum())
    out = {"model": kind, "threshold": thr, "tp": tp, "n_pos": int(y.sum()), "fp": fp, "n_neg": int((y == 0).sum()),
           "rules_subject4_second_measure": {"tp": 6, "n_pos": 17, "fp": 0, "n_neg": 20},
           "note": "3e lecture du sujet 4 (1re pour le classifieur) ; le sujet 4 n'est pas vierge pour les règles"}
    (OUT / "fall_learned_subject4.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"loso": cmd_loso, "final": cmd_final}.get(cmd, lambda: sys.exit(__doc__))()
