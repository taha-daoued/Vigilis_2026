"""Point d'entrée FastAPI : liaison entre le service IA, Firestore et le dashboard."""
import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import CurrentUser, ai_state, require_user
from app.config import get_settings
from app.detections import router as detections_router
from app.incidents import router as incidents_router
from app.realtime import RealtimeHub
from app.realtime import router as realtime_router
from app.media import VideoStore
from app.notifications import FcmPush, FirestoreDevices, InMemoryDevices, Notifier
from app.notifications import router as notifications_router
from app.reports import router as reports_router
from app.reports import videos_dir
from app.sos import router as sos_router
from app.sos import warm_up_repository


def purge_videos_forever() -> None:
    """Supprime les vidéos expirées au démarrage puis toutes les heures."""
    while True:
        try:
            VideoStore(videos_dir(get_settings())).purge()
        except Exception:  # noqa: BLE001 : la purge ne doit jamais arrêter le serveur
            logging.getLogger("app").warning("purge des vidéos impossible", exc_info=True)
        time.sleep(3600)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # En arrière-plan : le serveur répond tout de suite, la copie des alertes se charge pendant ce temps (environ 8 s mesurés).
    threading.Thread(target=warm_up_repository, daemon=True).start()
    threading.Thread(target=purge_videos_forever, daemon=True).start()
    yield


def create_app(warm_up: bool = False) -> FastAPI:
    """warm_up=True (serveur réel) : la copie en mémoire des alertes est chargée au démarrage, pas à la première alerte."""
    app = FastAPI(title="Vigilis API", lifespan=lifespan if warm_up else None)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.get("/health")
    def health():
        # Aucune donnée sensible : sert au tableau de bord « Santé » et aux tests.
        return {"status": "ok", "ai": ai_state(app.state.ai_seen, time.monotonic())}

    @app.get("/me")
    def me(user: CurrentUser = Depends(require_user)):
        """Renvoie l'identité vérifiée : le frontend s'en sert pour connaître son rôle."""
        return {"uid": user.uid, "email": user.email, "role": user.role}

    app.state.ai_seen = None  # aucun contact du service IA depuis le démarrage
    app.state.hub = RealtimeHub()  # administrateurs connectés en WebSocket (voir app/realtime.py)
    # Notifications réelles seulement pour le vrai serveur : les tests n'envoient jamais rien.
    app.state.devices = FirestoreDevices(get_settings()) if warm_up else InMemoryDevices()
    app.state.notifier = Notifier(app.state.devices, FcmPush(get_settings())) if warm_up else None
    app.include_router(notifications_router)
    app.include_router(sos_router)
    app.include_router(reports_router)
    app.include_router(incidents_router)
    app.include_router(detections_router)
    app.include_router(realtime_router)
    return app


app = create_app(warm_up=True)
