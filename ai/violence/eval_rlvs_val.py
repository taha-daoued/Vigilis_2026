"""Mesure sur un sous-ensemble ÉQUILIBRÉ de la VALIDATION RLVS (jamais le test). Seuil 0,5.
Usage : python violence/eval_rlvs_val.py <poids.pt> --tag B [--n 80]"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from eval_airtlab import metrics  # noqa: E402
from infer import load_model, read_clip, violence_probability  # noqa: E402
from trainlib import balanced_subset, rlvs_local_path  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("weights")
ap.add_argument("--tag", required=True)
ap.add_argument("--n", type=int, default=80)
ap.add_argument("--rlvs-dir", default="data/rlvs")
ap.add_argument("--out", default="../reports/data")
a = ap.parse_args()
rows = [{**r, "label": int(r["label"])} for r in csv.DictReader(open(HERE / "split.csv", encoding="utf-8")) if r["split"] == "val"]
sub = balanced_subset(rows, a.n)  # seul le split val peut être lu ici
model = load_model(a.weights)
t0, probs = time.time(), []
for r in sub:
    probs.append(violence_probability(model, read_clip(str(rlvs_local_path(Path(a.rlvs_dir), "val", r["path"])))))
res = {"tag": a.tag, "split": "val (sous-ensemble équilibré)", "n": len(sub), "weights": a.weights, "threshold": 0.5,
       "all": metrics([r["label"] for r in sub], probs), "seconds": round(time.time() - t0)}
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
(out / f"rlvs_val_{a.tag}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
with open(out / f"rlvs_val_{a.tag}_scores.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["path", "label", "prob"])
    for r, p in zip(sub, probs):
        w.writerow([r["path"], r["label"], round(p, 4)])
print(a.tag, json.dumps(res["all"]))
