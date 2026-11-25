"""Latence jusqu'à l'affichage : envoie N alertes de TEST au backend (POST /incidents) à des instants espacés et note,
en millisecondes d'horloge murale, le début et la fin de chaque POST. Le tableau de bord ouvert dans le navigateur note de son
côté l'instant où chaque alerte apparaît (voir ai/evaluation/latency_display_page.js) ; le rapprochement des deux fichiers
donne la latence de bout en bout, de l'envoi par le service IA à l'affichage.

Les alertes de test ont des caméras cam-eval-lat-NN : elles sont supprimées ensuite avec evaluation/cleanup_eval_alerts.py.
Usage (depuis ai/, backend lancé, tableau de bord administrateur ouvert) : python evaluation/profile_display.py [N] [pause_s]
"""
import json
import random
import sys
import time

import httpx

from vigilis_ai.config import load_config

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
PAUSE = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
cfg = load_config()
rows = []
random.seed(2026)  # la pause varie un peu pour ne pas tomber toujours sur la même phase du sondage de 2,5 s
with httpx.Client(timeout=15.0, headers={"X-API-Key": cfg.api_key}) as c:
    c.get(f"{cfg.api_url}/health")
    for i in range(N):
        cam = f"cam-eval-lat-{i:02d}"
        body = {"type": "chute", "score": 0.5, "position": {"lat": cfg.camera_lat, "lng": cfg.camera_lng},
                "cameraId": cam, "description": "alerte de test de latence (supprimée après la mesure)",
                "windowsConfirmed": 1}
        t0 = time.time() * 1000
        try:
            r = c.post(f"{cfg.api_url}/incidents", json=body)
        except httpx.TimeoutException:
            rows.append({"i": i, "cameraId": cam, "id": None, "post_start_ms": round(t0, 1), "post_end_ms": None, "erreur": "délai de 15 s dépassé"})
            print(f"{i:02d} POST : délai de 15 s dépassé", flush=True)
            time.sleep(PAUSE)
            continue
        t1 = time.time() * 1000
        assert r.status_code == 201, r.status_code
        rows.append({"i": i, "cameraId": cam, "id": r.json()["id"], "post_start_ms": round(t0, 1), "post_end_ms": round(t1, 1)})
        print(f"{i:02d} POST {t1 - t0:.0f} ms", flush=True)
        time.sleep(PAUSE + random.uniform(0, 2.5))
json.dump(rows, open("../reports/data/latency_display_posts.json", "w"), indent=1)
print("écrit : reports/data/latency_display_posts.json")
