"""Latence des modèles sur CE PC (CPU, sans GPU) : pose seule, pose avec VideoMAE en parallèle, VideoMAE (variantes).

Images réelles (vidéos GMDCSA24 de réglage), 640x480. Écrit reports/data/latency_models.json. Usage (depuis ai/) :
  python evaluation/profile_models.py
"""
import glob
import json
import statistics
import threading
import time

import cv2
import numpy as np
import torch

from vigilis_ai.pose import PoseEstimator
from vigilis_ai.violence import frames_to_tensor, load_model, violence_probability


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def stats(xs):
    return {"n": len(xs), "median": round(statistics.median(xs), 1), "p95": round(pct(xs, 95), 1),
            "max": round(max(xs), 1), "mean": round(statistics.mean(xs), 1)}


def load_frames(n=80):
    frames = []
    for path in sorted(glob.glob("data/gmdcsa24_eval/dev/*.mp4"))[:6]:
        cap = cv2.VideoCapture(path)
        while len(frames) < n:
            ok, f = cap.read()
            if not ok:
                break
            frames.append(cv2.resize(f, (640, 480)))
        cap.release()
        if len(frames) >= n:
            break
    return frames


def time_pose(frames, warm=5):
    est = PoseEstimator("models/yolo26n-pose.pt")
    ms = []
    for i, f in enumerate(frames):
        t = time.perf_counter()
        est.infer(f)
        if i >= warm:
            ms.append((time.perf_counter() - t) * 1000)
    return ms


def video_tensor(frames):
    idx = np.linspace(0, len(frames) - 1, 16).astype(int)
    return frames_to_tensor([frames[i] for i in idx])


def time_videomae(model, x, runs=8):
    with torch.no_grad():
        model(pixel_values=x)  # chauffe
        out = []
        for _ in range(runs):
            t = time.perf_counter()
            model(pixel_values=x)
            out.append((time.perf_counter() - t) * 1000)
    return out


if __name__ == "__main__":
    res = {"materiel": {"cpu": "AMD Ryzen 7 3750H (4 coeurs, 8 threads), sans GPU", "torch": torch.__version__,
                        "threads_torch": torch.get_num_threads()}}
    frames = load_frames()
    res["pose_seule_ms"] = stats(time_pose(frames))
    print("pose seule :", res["pose_seule_ms"], flush=True)

    model = load_model("models/videomae_best.pt")
    x = video_tensor(frames)
    res["videomae_fp32_ms"] = stats(time_videomae(model, x))
    print("videomae fp32 :", res["videomae_fp32_ms"], flush=True)

    # pose pendant que VideoMAE tourne en continu (cas réel de --fall --violence)
    stop = threading.Event()

    def busy():
        with torch.no_grad():
            while not stop.is_set():
                model(pixel_values=x)

    th = threading.Thread(target=busy, daemon=True)
    th.start()
    time.sleep(2)
    res["pose_avec_videomae_ms"] = stats(time_pose(frames))
    stop.set()
    th.join()
    print("pose avec videomae :", res["pose_avec_videomae_ms"], flush=True)

    # VideoMAE quantifié en entiers 8 bits (poids des couches linéaires) : plus rapide, précision à vérifier
    qmodel = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
    res["videomae_int8_ms"] = stats(time_videomae(qmodel, x))
    print("videomae int8 :", res["videomae_int8_ms"], flush=True)
    for nt in (2, 8):
        torch.set_num_threads(nt)
        res[f"videomae_fp32_{nt}_threads_ms"] = stats(time_videomae(model, x, runs=5))
        print(f"videomae fp32 {nt} threads :", res[f"videomae_fp32_{nt}_threads_ms"], flush=True)
    json.dump(res, open("../reports/data/latency_models.json", "w"), indent=2, ensure_ascii=False)
