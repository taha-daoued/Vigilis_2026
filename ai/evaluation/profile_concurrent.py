"""Pose et VideoMAE en même temps (comme `view --fall --violence`) : cadence de la pose et durée d'une fenêtre VideoMAE."""
import json
import statistics
import threading
import time

import torch

from evaluation.profile_models import load_frames, stats, video_tensor
from vigilis_ai.pose import PoseEstimator
from vigilis_ai.violence import load_model

frames = load_frames()
x = video_tensor(frames)
model = load_model("models/videomae_best.pt")
est = PoseEstimator("models/yolo26n-pose.pt")
for f in frames[:5]:
    est.infer(f)
vm_ms, stop = [], threading.Event()


def vm_loop():
    with torch.no_grad():
        while not stop.is_set():
            t = time.perf_counter()
            model(pixel_values=x)
            vm_ms.append((time.perf_counter() - t) * 1000)


th = threading.Thread(target=vm_loop, daemon=True)
th.start()
pose_ms, t0, i = [], time.perf_counter(), 0
while time.perf_counter() - t0 < 60:
    t = time.perf_counter()
    est.infer(frames[i % len(frames)])
    pose_ms.append((time.perf_counter() - t) * 1000)
    i += 1
stop.set()
th.join()
dur = time.perf_counter() - t0
res = {"duree_s": round(dur), "pose_images_par_s": round(len(pose_ms) / dur, 2), "pose_ms": stats(pose_ms),
       "videomae_fenetres": len(vm_ms), "videomae_ms": stats(vm_ms) if vm_ms else None,
       "videomae_fenetres_par_minute": round(len(vm_ms) / dur * 60, 1)}
print(json.dumps(res, indent=2))
json.dump(res, open("../reports/data/latency_concurrent.json", "w"), indent=2)
