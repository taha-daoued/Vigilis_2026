"""Même mesure que profile_camera.py, mais avec LatestFrameReader : âge de l'image rendue après un traitement lent."""
import json
import statistics
import time

import cv2

from vigilis_ai.capture import LatestFrameReader

cap = LatestFrameReader(cv2.VideoCapture(0))
for _ in range(15):
    cap.read()
time.sleep(3)                       # traitement très lent : l'ancien code aurait ~32 images périmées en attente
ok, _ = cap.read()
age_after_pause = cap.age_s * 1000
ages, t0 = [], time.perf_counter()
while time.perf_counter() - t0 < 8:  # traitement simulé de 300 ms par image
    time.sleep(0.3)
    cap.read()
    ages.append(cap.age_s * 1000)
res = {"age_image_apres_pause_3s_ms": round(age_after_pause), "age_median_avec_traitement_300ms_ms": round(statistics.median(ages)),
       "age_max_ms": round(max(ages)), "images_perimees_ecartees": cap.dropped}
cap.release()
print(json.dumps(res, indent=2))
before = json.load(open("../reports/data/latency_camera.json"))
before["apres_correctif"] = res
json.dump(before, open("../reports/data/latency_camera.json", "w"), indent=2)
