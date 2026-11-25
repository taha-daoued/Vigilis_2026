"""Étape 5 : fusion pose + vidéo pour la violence. Protocole déclaré avant les résultats : docs/PROTOCOLE_FUSION_POSE.md.

Sous-commandes (depuis ai/) :
  python evaluation/fusion_pose.py features val    # pose des clips de VALIDATION (RLVS val 80 + AIRTLab val 50) -> reports/data/fusion_pose_features_val.csv
  python evaluation/fusion_pose.py decide          # candidats G1, G2, L et références R0, R1 sur la validation ; dit si le test peut être lu
  python evaluation/fusion_pose.py test            # UNE lecture du test AIRTLab, seulement si `decide` l'a autorisée (fichier de décision)
Rien d'autre que des nombres n'est écrit : aucune image, aucun chemin personnel.
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA, AI = ROOT / "reports" / "data", ROOT / "ai"
AIRTLAB = AI / "data/airtlab/violence-detection-dataset"
RLVS_VAL = AI / "data/rlvs/clips_val"
POSE_W = AI / "models/yolo26n-pose.pt"
THR_B, THR_A, MIN_GAIN, N_BOOT, SEED = 0.9, 0.5, 0.03, 2000, 2026
FEATS = ["frac2", "dmin"]
NO_PAIR = 5.0   # valeur de dmin quand aucune image ne contient deux personnes
DECISION = DATA / "fusion_pose_decision.json"
TEST_DONE = AI / "data/airtlab/test_done_fusion_pose.json"


def clip_path(row, source):
    if source == "airtlab":
        return AIRTLAB / row["path"]
    parts = row["path"].replace("\\", "/").split("/")
    return RLVS_VAL / f"{parts[-2]}_{parts[-1]}"


def pose_features(model, path, n=16):
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        raise SystemExit(f"vidéo illisible : {Path(path).name}")
    idx = set(int(i) for i in np.linspace(0, total - 1, n))
    frames, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i in idx:
            frames.append(f)
        i += 1
    cap.release()
    n2, dists = 0, []
    for f in frames:
        r = model.predict(f, imgsz=640, conf=0.3, verbose=False, device="cpu")[0]
        if r.boxes is None or len(r.boxes) < 2:
            continue
        n2 += 1
        box = r.boxes.xyxy.numpy()
        kp, kc = r.keypoints.xy.numpy(), r.keypoints.conf.numpy()
        cs, hs = [], []
        for b, k, c in zip(box, kp, kc):
            torso = [j for j in (5, 6, 11, 12) if c[j] > 0.3]
            cs.append(k[torso].mean(axis=0) if torso else np.array([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]))
            hs.append(b[3] - b[1])
        best = min(np.linalg.norm(cs[a] - cs[b]) / max(1.0, (hs[a] + hs[b]) / 2) for a in range(len(cs)) for b in range(a + 1, len(cs)))
        dists.append(float(best))
    return {"frac2": round(n2 / max(1, len(frames)), 4), "dmin": round(float(np.median(dists)) if dists else NO_PAIR, 4), "n_frames": len(frames)}


def load_video_scores(split):
    """Lignes (source, label, event, prob B) des sorties stockées de B. RLVS : un événement = un clip."""
    rows = []
    for source, name in (("airtlab", f"airtlab_{split}_B_scores.csv"), ("rlvs", f"rlvs_{split}_B_scores.csv")):
        if split == "test" and source == "rlvs":
            continue          # test RLVS non relu (déclaré dans le protocole)
        with open(DATA / name, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                r["source"], r["event_id"] = source, r.get("event") or f"rlvs-{len(rows)}"
                rows.append(r)
    return rows


def cmd_features(split):
    if split != "val":
        raise SystemExit("`features` ne sert qu'à la validation ; le test passe par la sous-commande `test`.")
    from ultralytics import YOLO
    model = YOLO(str(POSE_W))
    out = []
    for r in load_video_scores(split):
        feat = pose_features(model, clip_path(r, r["source"]))
        out.append({"source": r["source"], "event": r["event_id"], "label": r["label"], "prob_B": r["prob"], **feat})
        print(len(out), r["source"], r["label"], feat, flush=True)
    path = DATA / f"fusion_pose_features_{split}.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("écrit", path)


# ----------------------------------------------------------------------------------- décision
def load_features(split):
    with open(DATA / f"fusion_pose_features_{split}.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {"source": np.array([r["source"] for r in rows]), "event": np.array([r["event"] for r in rows]),
            "y": np.array([int(r["label"]) for r in rows]), "pB": np.array([float(r["prob_B"]) for r in rows]),
            "X": np.array([[float(r[k]) for k in FEATS] for r in rows])}


def rates(pred, y):
    pos, neg = (y == 1).sum(), (y == 0).sum()
    return (pred[y == 1].mean() if pos else np.nan), ((~pred[y == 0]).mean() if neg else np.nan)


def criterion(pred, d):
    """Moyenne sur les deux sources de (rappel + spécificité - 1)."""
    vals = []
    for s in ("rlvs", "airtlab"):
        m = d["source"] == s
        r, sp = rates(pred[m], d["y"][m])
        vals.append(r + sp - 1)
    return float(np.mean(vals))


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def design(d):
    return np.column_stack([logit(d["pB"]), d["X"]])


def cv_logistic(d, folds=5):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    ev = np.unique(d["event"])
    rng = np.random.default_rng(SEED)
    rng.shuffle(ev)
    fold_of = {e: i % folds for i, e in enumerate(ev)}
    f = np.array([fold_of[e] for e in d["event"]])
    pred = np.zeros(len(d["y"]), dtype=bool)
    X = design(d)
    for k in range(folds):
        tr, te = f != k, f == k
        sc = StandardScaler().fit(X[tr])
        m = LogisticRegression(C=1.0, max_iter=1000).fit(sc.transform(X[tr]), d["y"][tr])
        pred[te] = m.predict_proba(sc.transform(X[te]))[:, 1] >= 0.5
    return pred


def cmd_decide():
    d = load_features("val")
    cand = {"R0 (A 0,5)": None, "R1 (B 0,9)": d["pB"] >= THR_B}
    cand["G1 (B 0,9 et frac2 >= 0,25)"] = (d["pB"] >= THR_B) & (d["X"][:, 0] >= 0.25)
    cand["G2 (B 0,9 et frac2 >= 0,5)"] = (d["pB"] >= THR_B) & (d["X"][:, 0] >= 0.5)
    cand["L (logistique, validation croisée par événement)"] = cv_logistic(d)
    res = {}
    for name, pred in cand.items():
        if pred is None:
            continue    # A : sorties de validation non rechargées ici ; référence déjà consignée dans docs/EVALUATION_VIOLENCE.md
        row = {"criterion": round(criterion(pred, d), 4)}
        for s in ("rlvs", "airtlab"):
            m = d["source"] == s
            r, sp = rates(pred[m], d["y"][m])
            row[s] = {"recall": round(float(r), 3), "specificity": round(float(sp), 3), "n_pos": int((d["y"][m] == 1).sum()), "n_neg": int((d["y"][m] == 0).sum())}
        res[name] = row
        print(name, json.dumps(row, ensure_ascii=False))
    ref = res["R1 (B 0,9)"]["criterion"]
    fus = {k: v for k, v in res.items() if not k.startswith("R")}
    best = max(fus, key=lambda k: fus[k]["criterion"])
    gain = round(fus[best]["criterion"] - ref, 4)
    allowed = gain >= MIN_GAIN
    out = {"reference_R1_criterion": ref, "best_fusion": best, "best_criterion": fus[best]["criterion"], "gain_vs_R1": gain,
           "min_gain_required": MIN_GAIN, "test_read_allowed": bool(allowed), "candidates": res}
    DECISION.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"meilleur candidat : {best} ; gain vs R1 = {gain:+.4f} (seuil {MIN_GAIN}) -> lecture du test {'AUTORISÉE' if allowed else 'NON autorisée'}")


def cmd_test():
    dec = json.loads(DECISION.read_text(encoding="utf-8"))
    if not dec["test_read_allowed"]:
        raise SystemExit("La validation n'autorise pas la lecture du test (gain insuffisant) : rien n'est lu.")
    if TEST_DONE.exists():
        raise SystemExit("Le test AIRTLab a déjà été lu pour la fusion pose : une seule lecture est permise.")
    raise SystemExit("à compléter seulement si la validation l'autorise")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "features":
        cmd_features(sys.argv[2])
    elif cmd == "decide":
        cmd_decide()
    elif cmd == "test":
        cmd_test()
    else:
        raise SystemExit(__doc__)
