"""Retard de la webcam : combien d'images périmées le pilote garde-t-il quand le traitement est plus lent que la caméra ?

Aucune image n'est enregistrée ni affichée. Usage (depuis ai/, webcam libre) : python evaluation/profile_camera.py
"""
import json
import time

import cv2

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    raise SystemExit("webcam indisponible (déjà utilisée ?)")
for _ in range(15):  # chauffe
    cap.read()
t0, n = time.perf_counter(), 0
while time.perf_counter() - t0 < 3:
    ok, _ = cap.read()
    n += int(ok)
fps = n / 3
res = {"fps_capture": round(fps, 1), "largeur": int(cap.get(3)), "hauteur": int(cap.get(4)), "backend": cap.getBackendName()}
# 1) on arrête de lire pendant 3 s (traitement très lent), puis on lit vite : combien d'images sont déjà en attente ?
time.sleep(3)
waits = []
for _ in range(60):
    t = time.perf_counter()
    cap.read()
    waits.append((time.perf_counter() - t) * 1000)
immediate = sum(1 for w in waits if w < 8)
res["images_en_attente_apres_3s_sans_lire"] = immediate
res["retard_max_estime_ms"] = round(immediate / fps * 1000)
# 2) traitement simulé de 300 ms par image pendant 8 s : durée réelle d'un read (une image périmée revient instantanément)
reads, t0 = [], time.perf_counter()
while time.perf_counter() - t0 < 8:
    time.sleep(0.3)
    t = time.perf_counter()
    cap.read()
    reads.append((time.perf_counter() - t) * 1000)
res["read_ms_median_avec_traitement_300ms"] = round(sorted(reads)[len(reads) // 2], 1)
cap.release()
print(json.dumps(res, indent=2))
json.dump(res, open("../reports/data/latency_camera.json", "w"), indent=2)
