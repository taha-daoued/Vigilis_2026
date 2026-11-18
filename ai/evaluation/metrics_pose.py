"""Qualité de la pose et du suivi (YOLO26n-pose) sur GMDCSA24 : à partir du cache de pose (aucun nouveau calcul).

Une seule personne est filmée dans ces vidéos : une 2e détection dans la même image est donc une fausse détection ;
plusieurs identifiants dans une vidéo = le suivi a « changé de personne » (rupture d'identité).
Les postures sont déduites du cadre : debout = largeur/hauteur <= 0,8, couchée >= 1,0.
La couverture (images sans aucune personne) n'est pas mesurable : le cache ne garde pas les images sans détection.
Écrit reports/data/pose_summary.json et pose_per_video.csv. Usage (depuis ai/) : python evaluation/metrics_pose.py
"""
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import cv2

from vigilis_ai.evaluate import VIDEO_EXT, extract
from vigilis_ai.fall import FallParams, extract_sample

ROOT, OUT = Path("data/gmdcsa24_eval"), Path("../reports/data")
STEP = 0.2  # intervalle d'échantillonnage du cache (≈ 5 images/s)


def posture(p):
    x1, y1, x2, y2 = p.box
    a = (x2 - x1) / max(y2 - y1, 1e-6)
    return "debout" if a <= 0.8 else "couche" if a >= 1.0 else "autre"


def main():
    prm = FallParams()
    per_video, agg = [], defaultdict(lambda: [0, 0, 0])  # posture -> [lignes, sans id, torse valide]
    ts_with, ts_expected, extra_dets, ts_total = 0, 0, 0, 0
    for split in ("dev", "final"):
        for v in sorted(p for p in (ROOT / split).iterdir() if p.suffix.lower() in VIDEO_EXT):
            frames, size = extract(v, lambda: None, ROOT / split / "pose_cache")
            cap = cv2.VideoCapture(str(v))
            dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30.0)
            cap.release()
            expected = int(dur / STEP)
            ids, no_id, valid = set(), 0, 0
            for t, persons in frames:
                ts_total += 1
                extra_dets += max(0, len(persons) - 1)
                for p in persons:
                    k = posture(p)
                    agg[k][0] += 1
                    agg[k][1] += p.track_id is None
                    ok = extract_sample(p, t, size, prm) is not None
                    agg[k][2] += ok
                    valid += ok
                    no_id += p.track_id is None
                    if p.track_id is not None:
                        ids.add(p.track_id)
            ts_with += len(frames)
            ts_expected += expected
            per_video.append({"split": split, "video": v.name, "duree_s": round(dur, 1), "echantillons_attendus": expected,
                              "echantillons_avec_personne": len(frames), "identifiants_distincts": len(ids),
                              "lignes_sans_id": no_id, "lignes_torse_valide": valid})
    with open(OUT / "pose_per_video.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(per_video[0]))
        w.writeheader()
        w.writerows(per_video)
    n_ids = [r["identifiants_distincts"] for r in per_video]
    summary = {
        "videos": len(per_video),
        "fausses_detections_supplementaires_par_image": round(extra_dets / max(ts_with, 1), 3),
        "identifiants_distincts_par_video_moyenne": round(statistics.mean(n_ids), 2),
        "videos_avec_rupture_identite (>1 id)": sum(n > 1 for n in n_ids),
        "par_posture": {k: {"lignes": a, "sans_identifiant_pct": round(100 * b / a, 1), "torse_exploitable_pct": round(100 * c / a, 1)}
                        for k, (a, b, c) in agg.items()},
    }
    (OUT / "pose_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
