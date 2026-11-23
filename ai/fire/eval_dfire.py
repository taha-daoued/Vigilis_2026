"""Évaluation du détecteur feu/fumée sur D-Fire : image par image (présence de feu, de fumée) et, avec --map, boîtes (mAP).

  --split val  : validation (réglage du seuil de confiance, comparaison des modèles).
  --split test : test OFFICIEL, verrouillé : UNE seule lecture par étiquette de modèle (fichier-témoin) ; --force est un
                 contournement à justifier dans le rapport.
Le détecteur est interrogé à une confiance basse (0,05) une seule fois ; les seuils sont ensuite appliqués sur les scores
enregistrés (meilleure confiance par classe et par image) : rien n'est relancé pour changer de seuil.

Usage (depuis ai/) :
  python fire/eval_dfire.py runs/fire/yolo_n/weights/best.pt --tag n --split val
  python fire/eval_dfire.py runs/fire/yolo_n/weights/best.pt --tag n --split test --conf 0.4   # conf choisie sur la validation
"""
import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fire_metrics as M  # noqa: E402

LOW_CONF = 0.05


def _num(x):
    """Arrondi ; NaN (une seule classe dans le jeu) devient None pour rester un JSON valide."""
    return None if x != x else round(x, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--root", default="data/dfire")
    ap.add_argument("--split", choices=["val", "test"], default="val")
    ap.add_argument("--conf", type=float, default=0.4, help="seuil du feu (à choisir sur la validation)")
    ap.add_argument("--smoke-conf", type=float, default=None, help="seuil de la fumée (défaut : le même que --conf)")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--limit", type=int, default=0, help="n'évaluer que n images (vérification technique)")
    ap.add_argument("--map", action="store_true", help="calcule aussi le mAP des boîtes (ultralytics val)")
    ap.add_argument("--out", default="../reports/data")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    root, out = Path(a.root), Path(a.out)
    marker = root / f"test_done_{a.tag}.json"
    if a.split == "test" and not a.limit and marker.exists() and not a.force:
        sys.exit(f"Le test a déjà été lu pour le modèle « {a.tag} » ({marker}). Refus de recommencer sans --force.")
    paths = [p for p in (root / f"{a.split}.txt").read_text(encoding="utf-8").split("\n") if p.strip()]
    if a.limit:
        paths = paths[: a.limit]

    from ultralytics import YOLO
    model = YOLO(a.weights)
    rows, times = [], []
    for p in paths:
        t = time.perf_counter()
        r = model.predict(p, imgsz=a.imgsz, conf=LOW_CONF, device="cpu", verbose=False)[0]
        times.append(time.perf_counter() - t)
        best = {0: 0.0, 1: 0.0}
        for c, cf in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist()):
            best[int(c)] = max(best[int(c)], float(cf))
        truth = M.labels_of(p)
        rows.append({"path": p, "has_smoke": int(0 in truth), "has_fire": int(1 in truth),
                     "conf_smoke": round(best[0], 4), "conf_fire": round(best[1], 4)})

    res = {"tag": a.tag, "split": a.split, "weights": a.weights, "n": len(rows), "conf_feu": a.conf, "conf_fumee": a.smoke_conf if a.smoke_conf is not None else a.conf, "imgsz": a.imgsz,
           "temps_par_image_ms_cpu": round(1000 * statistics.mean(times), 1)}
    for name, key, ckey in (("feu", "has_fire", "conf_fire"), ("fumee", "has_smoke", "conf_smoke")):
        y, s = [r[key] for r in rows], [r[ckey] for r in rows]
        m = M.confusion(y, s, a.conf if name == "feu" else (a.smoke_conf if a.smoke_conf is not None else a.conf))
        m["auc"] = _num(M.auc(y, s))
        m["recall_ic95"] = [round(v, 4) for v in M.wilson(m["tp"], m["tp"] + m["fn"])]
        m["specificity_ic95"] = [round(v, 4) for v in M.wilson(m["tn"], m["tn"] + m["fp"])]
        res[name] = m
    # « incident » = feu OU fumée : ce que verra l'opérateur
    y = [int(r["has_fire"] or r["has_smoke"]) for r in rows]
    s = [max(r["conf_fire"], r["conf_smoke"]) for r in rows]
    sc = a.smoke_conf if a.smoke_conf is not None else a.conf
    # alerte « feu OU fumée » avec un seuil par classe : feu >= a.conf ou fumée >= sc (on compare les rapports conf/seuil)
    s2 = [max(r["conf_fire"] / a.conf, r["conf_smoke"] / sc) for r in rows]
    res["feu_ou_fumee"] = {**M.confusion(y, s2, 1.0), "thr": f"feu>={a.conf} ou fumee>={sc}", "auc": _num(M.auc(y, s))}
    if a.map and not a.limit:
        v = model.val(data=str(root / "dfire.yaml"), split=a.split, imgsz=a.imgsz, device="cpu", verbose=False, plots=False)
        res["map50"], res["map50_95"] = round(float(v.box.map50), 4), round(float(v.box.map), 4)

    out.mkdir(parents=True, exist_ok=True)
    base = f"dfire_{a.split}_{a.tag}"
    if not a.limit:
        (out / f"{base}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        with open(out / f"{base}_scores.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        if a.split == "test":
            marker.write_text(json.dumps({"tag": a.tag, "weights": a.weights, "conf_feu": a.conf, "conf_fumee": a.smoke_conf, "n": len(rows)}), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
