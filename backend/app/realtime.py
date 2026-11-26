"""WebSocket vers les administrateurs : un simple signal « quelque chose a changé ».

Le message ne contient ni alerte, ni position, ni jeton : le navigateur relit ensuite /incidents (servi depuis la copie
en mémoire, voir app/cache.py). Ainsi les droits sont vérifiés par la route habituelle, et rien de sensible ne circule ici.

Authentification : un navigateur ne peut pas envoyer d'en-tête Authorization sur un WebSocket, et mettre le jeton dans l'URL
l'écrirait dans les journaux du serveur. Le client envoie donc son jeton Firebase dans le PREMIER message ; le serveur le
vérifie (même vérificateur que le reste de l'API), exige le rôle admin et ferme la connexion sinon.
Limite assumée : un seul processus (les connexions sont en mémoire), et le jeton n'est vérifié qu'à l'ouverture.
"""
import asyncio
import json
import logging
import threading

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from starlette.requests import HTTPConnection

from app.auth import TokenVerifier, get_verifier
from app.config import Settings, get_settings

log = logging.getLogger("app.realtime")

AUTH_TIMEOUT_S = 5.0  # délai pour envoyer le jeton après l'ouverture
SEND_TIMEOUT_S = 2.0  # un client trop lent est retiré, il ne bloque pas les autres
MAX_CLIENTS = 50
POLICY_VIOLATION = 1008
TRY_AGAIN_LATER = 1013
MESSAGE = json.dumps({"type": "changed"})

router = APIRouter()


class RealtimeHub:
    """Liste des administrateurs connectés. notify() peut être appelé depuis n'importe quel fil (les routes sont synchrones)."""

    def __init__(self, max_clients: int = MAX_CLIENTS):
        self.max_clients = max_clients
        self._lock = threading.Lock()
        self._clients: dict[WebSocket, tuple[asyncio.AbstractEventLoop, asyncio.Lock]] = {}

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._clients)

    def register(self, ws: WebSocket) -> bool:
        """À appeler depuis la boucle d'événements. Faux si la limite est atteinte."""
        with self._lock:
            if len(self._clients) >= self.max_clients:
                return False
            self._clients[ws] = (asyncio.get_running_loop(), asyncio.Lock())
            return True

    def unregister(self, ws: WebSocket) -> None:
        with self._lock:
            self._clients.pop(ws, None)

    def notify(self) -> None:
        """Prévient tous les administrateurs connectés ; ne bloque jamais et ne lève jamais d'exception."""
        with self._lock:
            targets = list(self._clients.items())
        for ws, (loop, lock) in targets:
            try:
                asyncio.run_coroutine_threadsafe(self._send(ws, lock), loop)
            except RuntimeError:  # boucle fermée : le client est parti
                self.unregister(ws)

    async def _send(self, ws: WebSocket, lock: asyncio.Lock) -> None:
        try:
            async with lock:  # un seul envoi à la fois par connexion
                await asyncio.wait_for(ws.send_text(MESSAGE), SEND_TIMEOUT_S)
        except Exception:  # noqa: BLE001 : client mort, trop lent ou déjà fermé
            self.unregister(ws)


def get_hub(conn: HTTPConnection) -> RealtimeHub:
    """Le concentrateur de l'application (un par application, donc un par test). Sert aux routes HTTP et au WebSocket."""
    return conn.app.state.hub


@router.websocket("/ws")
async def realtime(
    ws: WebSocket,
    settings: Settings = Depends(get_settings),
    verifier: TokenVerifier = Depends(get_verifier),
    hub: RealtimeHub = Depends(get_hub),
):
    origin = ws.headers.get("origin")
    if origin is not None and origin not in settings.origins:  # CORS ne protège pas les WebSocket : contrôle explicite
        await ws.close(code=POLICY_VIOLATION)
        return
    await ws.accept()
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), AUTH_TIMEOUT_S))
        token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
        if not isinstance(token, str) or not token:
            raise ValueError("premier message invalide")
        claims = await run_in_threadpool(verifier.verify, token)  # appel bloquant : hors de la boucle
        if claims.get("role") != "admin":
            raise PermissionError("réservé aux administrateurs")
    except WebSocketDisconnect:
        return
    except Exception:  # noqa: BLE001 : délai dépassé, JSON invalide, jeton invalide, pas admin : même fermeture, sans détail
        await ws.close(code=POLICY_VIOLATION)
        return
    if not hub.register(ws):
        await ws.close(code=TRY_AGAIN_LATER)
        return
    try:
        await ws.send_text(json.dumps({"type": "ready"}))
        while True:  # on n'attend rien du client ; la lecture sert à détecter la déconnexion
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.unregister(ws)
