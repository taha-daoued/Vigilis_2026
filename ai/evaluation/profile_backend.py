"""Latence du backend : POST /incidents (service IA -> FastAPI -> Firestore) puis lecture GET /incidents côté dashboard.

Crée 12 alertes de TEST (caméras cam-eval-N, score 0.5) puis les supprime avec evaluation/cleanup_eval_alerts.py.
Usage (depuis ai/, backend lancé) : python evaluation/profile_backend.py
"""
import json
import statistics
import time

import httpx

from vigilis_ai.config import load_config

cfg = load_config()
N = 12
post_ms = []
with httpx.Client(timeout=15.0, headers={"X-API-Key": cfg.api_key}) as c:
    c.get(f"{cfg.api_url}/health")  # chauffe de la connexion
    for i in range(N):
        body = {"type": "chute", "score": 0.5, "position": {"lat": cfg.camera_lat, "lng": cfg.camera_lng},
                "cameraId": f"cam-eval-{i:02d}", "description": "alerte de test de latence (supprimée après la mesure)",
                "windowsConfirmed": 1}
        t = time.perf_counter()
        r = c.post(f"{cfg.api_url}/incidents", json=body)
        post_ms.append((time.perf_counter() - t) * 1000)
        assert r.status_code == 201, r.status_code
    health = []
    for _ in range(20):
        t = time.perf_counter()
        c.get(f"{cfg.api_url}/health")
        health.append((time.perf_counter() - t) * 1000)


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(p / 100 * (len(xs) - 1)))]


res = {"post_incidents_ms": {"n": N, "median": round(statistics.median(post_ms), 0), "p95": round(pct(post_ms, 95), 0),
                             "min": round(min(post_ms), 0), "max": round(max(post_ms), 0)},
       "health_ms": {"n": 20, "median": round(statistics.median(health), 1), "p95": round(pct(health, 95), 1)},
       "remarque": "POST = verification de la cle, controle de doublon, ecriture de l'alerte et du journal dans Firestore (europe-west8)"}
print(json.dumps(res, indent=2))
json.dump(res, open("../reports/data/latency_backend.json", "w"), indent=2)
