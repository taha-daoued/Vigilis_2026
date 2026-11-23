"""Fausses alertes d'incendie sur des vidéos SANS feu (D-Fire : dossier de vidéos « FP », scènes pièges : brouillard, phares, pluie, soleil).

1. le détecteur est lancé une seule fois par vidéo, à la cadence du direct (`--fps`, 1 image/s par défaut), à confiance basse ;
2. les détections sont enregistrées (JSON) : on peut ensuite essayer plusieurs confiances et règles de persistance SANS relancer le modèle ;
3. pour chaque réglage, on compte les images avec détection et les ALERTES (règle FireDecision), et on donne les alertes par heure.

Ces vidéos ne contiennent pas de feu : elles mesurent les fausses alertes, pas la rapidité de détection. Utilisées pour RÉGLER la règle :
elles ne sont donc pas un test indépendant (voir docs/INCENDIE.md).

Usage (depuis ai/) :
  python fire/eval_videos.py data/dfire_videos --weights runs/fire/yolo_n/best.pt           # détecte et enregistre
  python fire/eval_videos.py data/dfire_videos --sweep                                     # balayage sur les détections enregistrées
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vigilis_ai.fire import Detection, FireDecision, FireParams  # noqa: E402

LOW_CONF = 0.15
NAMES = {0: "smoke", 1: "fire"}


def detect_videos(folder: Path, weights: str, fps: float, imgsz: int = 640) -> dict:
    import cv2
    from ultralytics import YOLO
    model = YOLO(weights)
    out = {}
    for p in sorted(folder.glob("*.mp4"), key=lambda x: (len(x.stem), x.stem)):
        cap = cv2.VideoCapture(str(p))
        vfps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        step = max(1, round(vfps / fps))
        frames = []
        for i in range(0, n, step):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, img = cap.read()
            if not ok:
                break
            r = model.predict(img, imgsz=imgsz, conf=LOW_CONF, device="cpu", verbose=False)[0]
            h, w = img.shape[:2]
            dets = [{"label": NAMES[int(c)], "conf": round(float(cf), 4),
                     "box": [round(v, 4) for v in (b[0] / w, b[1] / h, b[2] / w, b[3] / h)]}
                    for c, cf, b in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxy.tolist())]
            frames.append({"t": round(i / vfps, 3), "dets": dets})
        cap.release()
        out[p.name] = {"duration_s": round(n / vfps, 2), "fps": vfps, "frames": frames}
        print(p.name, len(frames), "images,", sum(1 for f in frames if f["dets"]), "avec détection (conf >=", LOW_CONF, ")", flush=True)
    return out


def alerts_for(video: dict, prm: FireParams) -> list:
    dec = FireDecision(prm)
    out = []
    for fr in video["frames"]:
        dets = [Detection(d["label"], d["conf"], tuple(d["box"])) for d in fr["dets"]]
        ev = dec.update(dets, fr["t"])
        if ev:
            out.append((fr["t"], ev.kind, ev.score))
    return out


def sweep(data: dict) -> list[dict]:
    total_h = sum(v["duration_s"] for v in data.values()) / 3600
    rows = []
    for conf, min_hits, window_s in itertools.product((0.25, 0.3, 0.4, 0.5), (1, 3, 5), (5.0, 10.0)):
        prm = FireParams(fire_conf=conf, smoke_conf=conf, min_hits=min_hits, window_s=window_s, min_span_s=0.0 if min_hits == 1 else 2.0)
        al = {name: alerts_for(v, prm) for name, v in data.items()}
        n_al = sum(len(a) for a in al.values())
        frames_det = sum(1 for v in data.values() for f in v["frames"]
                         if any(d["conf"] >= conf for d in f["dets"]))
        n_frames = sum(len(v["frames"]) for v in data.values())
        rows.append({"conf": conf, "min_hits": min_hits, "window_s": window_s, "alertes": n_al,
                     "videos_avec_alerte": sum(1 for a in al.values() if a), "images_avec_detection": frames_det,
                     "images": n_frames, "alertes_par_heure": round(n_al / total_h, 1)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--weights", default=None)
    ap.add_argument("--fps", type=float, default=1.0, help="cadence d'analyse simulée (images par seconde)")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--out", default="../reports/data")
    a = ap.parse_args()
    folder, out = Path(a.folder), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "dfire_videos_detections.json"
    if a.weights:
        data = detect_videos(folder, a.weights, a.fps)
        cache.write_text(json.dumps({"weights": a.weights, "fps": a.fps, "videos": data}, ensure_ascii=False), encoding="utf-8")
    if a.sweep:
        data = json.loads(cache.read_text(encoding="utf-8"))["videos"]
        rows = sweep(data)
        (out / "dfire_videos_sweep.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        h = sum(v["duration_s"] for v in data.values()) / 3600
        print(f"{len(data)} vidéos, {h * 60:.1f} min sans feu")
        print("conf hits fenêtre | alertes (vidéos) | images avec détection | alertes/heure")
        for r in rows:
            print(f"{r['conf']:.2f} {r['min_hits']:>4} {r['window_s']:>5.0f}s | {r['alertes']:>3} ({r['videos_avec_alerte']:>2}) | "
                  f"{r['images_avec_detection']:>3}/{r['images']} | {r['alertes_par_heure']}")


if __name__ == "__main__":
    main()
