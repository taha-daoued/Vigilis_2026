"""Étape 4 : export ONNX (VideoMAE A, YOLO26n-pose, YOLO26n incendie), parité des sorties et latence CPU, PyTorch contre ONNX Runtime.

Mesure seulement : le service IA (ai/) continue d'utiliser PyTorch. Entrées = vidéos GMDCSA24 de réglage (déjà utilisées par
profile_models.py), lues en local ; aucune image n'est écrite. Mêmes threads des deux côtés, mêmes entrées, même session.
Usage (depuis la racine du dépôt) :
  ai_onnx\\venv\\Scripts\\python.exe ai_onnx\\evaluation\\export_onnx.py --out reports\\data\\onnx_parity_latency.json
"""
import argparse
import glob
import json
import platform
import shutil
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "ai"
ONNX_DIR = ROOT / "ai_onnx" / "models"
sys.path.insert(0, str(AI))
THREADS, WARMUP = 8, 3


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def stats(xs):
    return {"n": len(xs), "median_ms": round(statistics.median(xs), 1), "p95_ms": round(pct(xs, 95), 1), "mean_ms": round(statistics.mean(xs), 1)}


def read_videos(size, per_video, n_videos=6):
    out = []
    for path in sorted(glob.glob(str(AI / "data/gmdcsa24_eval/dev/*.mp4")))[:n_videos]:
        cap = cv2.VideoCapture(path)
        frames = []
        while len(frames) < per_video:
            ok, f = cap.read()
            if not ok:
                break
            frames.append(cv2.resize(f, size))
        cap.release()
        out.append(frames)
    if not out:
        raise SystemExit("aucune vidéo de réglage trouvée dans ai/data/gmdcsa24_eval/dev")
    return out


def timed(fn, inputs, repeats):
    for x in inputs[:WARMUP]:
        fn(x)
    ts = []
    for i in range(repeats):
        x = inputs[i % len(inputs)]
        t0 = time.perf_counter()
        fn(x)
        ts.append((time.perf_counter() - t0) * 1000)
    return ts


# ---------------------------------------------------------------- VideoMAE
def videomae(variant, n_windows, repeats):
    import onnxruntime as ort
    import torch
    from vigilis_ai.violence import frames_to_tensor, load_model, resolve_violence_model
    torch.set_num_threads(THREADS)
    name, weights, thr = resolve_violence_model(variant)
    model = load_model(str(weights))
    vids = read_videos((224, 224), per_video=400)
    windows = []
    for frames in vids:                       # fenêtres de 100 images consécutives, 16 images régulièrement espacées
        for s in range(0, max(1, len(frames) - 99), 100):
            chunk = frames[s:s + 100]
            windows.append(frames_to_tensor([chunk[int(i)] for i in np.linspace(0, len(chunk) - 1, 16)]))
    windows = windows[:n_windows]
    ONNX_DIR.mkdir(parents=True, exist_ok=True)
    path = ONNX_DIR / f"videomae_{name}.onnx"
    class Wrap(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, x):
            return self.m(pixel_values=x).logits
    wrap = Wrap(model).eval()
    t0 = time.perf_counter()
    try:
        torch.onnx.export(wrap, (windows[0],), str(path), input_names=["pixel_values"], output_names=["logits"], opset_version=17, dynamo=False)
        how = "torch.onnx.export (TorchScript, opset 17)"
    except Exception as e:  # repli sur l'exporteur dynamo, noté dans le résultat
        print("export TorchScript échoué :", type(e).__name__, str(e)[:200], flush=True)
        torch.onnx.export(wrap, (windows[0],), str(path), input_names=["pixel_values"], output_names=["logits"], opset_version=17, dynamo=True)
        how = "torch.onnx.export (dynamo, opset 17)"
    export_s = time.perf_counter() - t0
    so = ort.SessionOptions()
    so.intra_op_num_threads = THREADS
    sess = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
    with torch.no_grad():
        ref = [wrap(w).numpy() for w in windows]
    got = [sess.run(None, {"pixel_values": w.numpy()})[0] for w in windows]
    def prob(l):
        e = np.exp(l - l.max()); return float((e / e.sum())[0, 1] if l.ndim == 2 else (e / e.sum())[1])
    dl = max(float(np.abs(a - b).max()) for a, b in zip(ref, got))
    dp = max(abs(prob(a) - prob(b)) for a, b in zip(ref, got))
    flips = sum((prob(a) >= 0.5) != (prob(b) >= 0.5) for a, b in zip(ref, got))
    def run_t(w):
        with torch.no_grad():
            wrap(w)
    t_torch = timed(run_t, windows, repeats)
    t_onnx = timed(lambda w: sess.run(None, {"pixel_values": w.numpy()}), windows, repeats)
    return {"model": f"VideoMAE {name}", "export": how, "export_s": round(export_s, 1), "onnx_mb": round(path.stat().st_size / 1e6, 1),
            "n_windows": len(windows), "max_abs_logit_diff": dl, "max_abs_prob_diff": dp, "decision_flips_at_0.5": int(flips),
            "latency_pytorch": stats(t_torch), "latency_onnx": stats(t_onnx)}


# ---------------------------------------------------------------- YOLO (pose, incendie)
def yolo(label, weights_rel, n_frames, repeats):
    import torch
    from ultralytics import YOLO
    torch.set_num_threads(THREADS)
    ONNX_DIR.mkdir(parents=True, exist_ok=True)
    src = AI / weights_rel
    local = ONNX_DIR / src.name
    shutil.copy2(src, local)
    pt = YOLO(str(local))
    t0 = time.perf_counter()
    onnx_path = pt.export(format="onnx", imgsz=640, opset=17, simplify=False, verbose=False)
    export_s = time.perf_counter() - t0
    ox = YOLO(str(onnx_path), task=pt.task)
    # Même entrée carrée 640x640 (bandes grises 114) pour les deux : l'ONNX est à taille fixe, PyTorch utiliserait sinon un rectangle 640x480
    # et les deux modèles ne verraient pas les mêmes pixels (écart de prétraitement, pas d'export).
    frames = [cv2.copyMakeBorder(f, 80, 80, 0, 0, cv2.BORDER_CONSTANT, value=(114, 114, 114))
              for v in read_videos((640, 480), per_video=60) for f in v[::6]][:n_frames]
    ref = [pt.predict(f, imgsz=640, conf=0.25, verbose=False, device="cpu")[0] for f in frames]
    got = [ox.predict(f, imgsz=640, conf=0.25, verbose=False, device="cpu")[0] for f in frames]
    count_diff = sum(len(a.boxes) != len(b.boxes) for a, b in zip(ref, got))
    box_d, conf_d, kp_d = [], [], []
    for a, b in zip(ref, got):
        if len(a.boxes) and len(a.boxes) == len(b.boxes):
            oa, ob = a.boxes.conf.argsort(descending=True), b.boxes.conf.argsort(descending=True)
            box_d.append(float((a.boxes.xyxy[oa] - b.boxes.xyxy[ob]).abs().max()))
            conf_d.append(float((a.boxes.conf[oa] - b.boxes.conf[ob]).abs().max()))
            if a.keypoints is not None and b.keypoints is not None:
                kp_d.append(float((a.keypoints.xy[oa] - b.keypoints.xy[ob]).abs().max()))
    t_pt = timed(lambda f: pt.predict(f, imgsz=640, conf=0.25, verbose=False, device="cpu"), frames, repeats)
    t_ox = timed(lambda f: ox.predict(f, imgsz=640, conf=0.25, verbose=False, device="cpu"), frames, repeats)
    return {"model": label, "export": "ultralytics export onnx (opset 17, imgsz 640)", "export_s": round(export_s, 1),
            "onnx_mb": round(Path(onnx_path).stat().st_size / 1e6, 1), "n_frames": len(frames),
            "frames_with_different_box_count": int(count_diff), "frames_with_same_count_compared": len(box_d),
            "max_box_diff_px": max(box_d) if box_d else None, "max_conf_diff": max(conf_d) if conf_d else None,
            "max_keypoint_diff_px": max(kp_d) if kp_d else None,
            "latency_pytorch": stats(t_pt), "latency_onnx": stats(t_ox)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", choices=("violence", "pose", "fire"), default=None)
    ap.add_argument("--variant", default="A")
    ap.add_argument("--windows", type=int, default=20)
    ap.add_argument("--repeats-violence", type=int, default=20)
    ap.add_argument("--repeats-yolo", type=int, default=30)
    a = ap.parse_args()
    import onnxruntime, torch, ultralytics
    res = {"env": {"python": platform.python_version(), "torch": torch.__version__, "onnxruntime": onnxruntime.__version__,
                   "ultralytics": ultralytics.__version__, "threads": THREADS, "warmup": WARMUP, "cpu": platform.processor()},
           "inputs": "vidéos GMDCSA24 de réglage (ai/data/gmdcsa24_eval/dev), lues en local, rien d'écrit", "results": []}
    if a.only in (None, "violence"):
        res["results"].append(videomae(a.variant, a.windows, a.repeats_violence)); print(res["results"][-1], flush=True)
    if a.only in (None, "pose"):
        res["results"].append(yolo("YOLO26n-pose", "models/yolo26n-pose.pt", 50, a.repeats_yolo)); print(res["results"][-1], flush=True)
    if a.only in (None, "fire"):
        res["results"].append(yolo("YOLO26n incendie (D-Fire)", "models/fire_yolo_n.pt", 50, a.repeats_yolo)); print(res["results"][-1], flush=True)
    Path(a.out).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print("écrit", a.out)


if __name__ == "__main__":
    main()
