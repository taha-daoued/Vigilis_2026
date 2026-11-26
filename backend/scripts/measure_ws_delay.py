"""Mesure le délai entre l'enregistrement d'un incident et l'arrivée du signal WebSocket chez un administrateur.

Serveur uvicorn RÉEL (donc la bibliothèque `websockets` est vraiment utilisée), mais dépôt en mémoire et faux vérificateur de jetons :
aucune écriture dans Firestore, aucun vrai jeton. Mesure locale (même machine) : elle n'inclut ni le réseau ni Firestore.

Lancer depuis backend/ :  python -m scripts.measure_ws_delay [--n 200] [--clients 1]
Sortie : reports/data/ws_delay.json
"""
import argparse
import asyncio
import json
import statistics
import threading
import time
from pathlib import Path

import httpx
import uvicorn
import websockets

from app.auth import get_verifier
from app.config import Settings, get_settings
from app.main import create_app
from app.repository import InMemoryRepository
from app.sos import get_repository

PORT = 8765
KEY = "cle-de-mesure"
ORIGIN = "http://localhost:5173"
OUT = Path(__file__).resolve().parents[2] / "reports" / "data" / "ws_delay.json"


class AdminVerifier:
    def verify(self, token: str) -> dict:
        if token != "admin-de-mesure":
            raise ValueError("jeton invalide")
        return {"uid": "a1", "email": "admin@test", "role": "admin"}


def start_server() -> uvicorn.Server:
    repo = InMemoryRepository()
    app = create_app()
    app.dependency_overrides[get_verifier] = lambda: AdminVerifier()
    app.dependency_overrides[get_settings] = lambda: Settings(ai_api_key=KEY, allowed_origins=ORIGIN)
    app.dependency_overrides[get_repository] = lambda: repo
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError("le serveur n'a pas démarré")


async def admin_listener(received: list[float], ready: asyncio.Event) -> None:
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", origin=ORIGIN) as ws:
        await ws.send(json.dumps({"type": "auth", "token": "admin-de-mesure"}))
        assert json.loads(await ws.recv())["type"] == "ready"
        ready.set()
        async for msg in ws:
            if json.loads(msg)["type"] == "changed":
                received.append(time.perf_counter())


async def main(n: int, clients: int) -> None:
    server = start_server()
    try:
        ready = [asyncio.Event() for _ in range(clients)]
        logs: list[list[float]] = [[] for _ in range(clients)]
        tasks = [asyncio.create_task(admin_listener(logs[i], ready[i])) for i in range(clients)]
        await asyncio.wait_for(asyncio.gather(*(e.wait() for e in ready)), 10)
        delays_ms: list[float] = []
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{PORT}") as http:
            for i in range(n):
                body = {"type": "violence", "score": 0.9, "position": {"lat": 6.5, "lng": 3.4}, "cameraId": f"cam-mesure-{i}",
                        "description": "mesure", "windowsConfirmed": 1}
                before = [len(l) for l in logs]
                t0 = time.perf_counter()
                r = await http.post("/incidents", json=body, headers={"X-API-Key": KEY})
                assert r.status_code == 201, r.text
                t_post = time.perf_counter()  # réponse reçue : l'incident est enregistré
                deadline = t_post + 2
                while any(len(logs[k]) == before[k] for k in range(clients)) and time.perf_counter() < deadline:
                    await asyncio.sleep(0.0005)
                lost = [k for k in range(clients) if len(logs[k]) == before[k]]
                if lost:
                    raise RuntimeError(f"signal non reçu (essai {i}, clients {lost})")
                # délai entre le début de la requête et le signal le plus tardif reçu
                delays_ms.append((max(logs[k][before[k]] for k in range(clients)) - t0) * 1000)
                await asyncio.sleep(0.02)
        for t in tasks:
            t.cancel()
        d = sorted(delays_ms)
        result = {
            "n": n, "clients": clients, "unit": "ms", "from": "début du POST /incidents", "to": "signal reçu (dernier client)",
            "median": round(statistics.median(d), 2), "p95": round(d[int(0.95 * (len(d) - 1))], 2), "max": round(d[-1], 2),
            "conditions": "même machine, dépôt en mémoire, sans Firestore ni réseau ; borne basse, pas la latence de démonstration",
        }
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        server.should_exit = True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--clients", type=int, default=1)
    a = ap.parse_args()
    asyncio.run(main(a.n, a.clients))
