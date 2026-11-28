"""POST /sos : voie directe, sans IA. Le serveur décide de tout sauf de la position."""
import os
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.auth import CurrentUser, require_user
from app.config import Settings, get_settings
from app.models import PositionUpdate, SituationUpdate, SosRequest
from app.notifications import get_announcer
from app.cache import CachedRepository, FirestoreChangeSource
from app.realtime import RealtimeHub, get_hub
from app.repository import AlertRepository, FirestoreRepository

router = APIRouter()
DEDUP_WINDOW = timedelta(seconds=60)  # un double appui n'envoie pas deux alertes
SITUATION_LABEL = {"braquage": "Braquage", "enlevement": "Enlèvement", "suivi": "On me suit"}
TRACKING_MAX = timedelta(hours=2)  # un SOS oublié ouvert ne suit pas quelqu'un indéfiniment
MIN_POSITION_INTERVAL = timedelta(seconds=3)  # limite les écritures Firestore
TRAIL_MAX = 120  # points de trace gardés dans l'alerte


_shared: AlertRepository | None = None
_shared_lock = threading.Lock()


def get_repository(settings: Settings = Depends(get_settings)) -> AlertRepository:
    """Un seul dépôt pour tout le processus : la copie en mémoire (voir app/cache.py) est partagée par les requêtes.

    ALERTS_CACHE=off (variable d'environnement) désactive la copie et revient aux lectures directes.
    """
    global _shared
    if os.environ.get("ALERTS_CACHE", "on").lower() == "off":
        return FirestoreRepository(settings)
    with _shared_lock:
        if _shared is None:
            _shared = CachedRepository(FirestoreRepository(settings), FirestoreChangeSource(settings))
        return _shared


def warm_up_repository() -> None:
    """Charge la copie en mémoire dès le démarrage ; sans effet si elle est désactivée ou si Firebase n'est pas joignable."""
    try:
        repo = get_repository(get_settings())
        if isinstance(repo, CachedRepository):
            repo._ready()
    except Exception:  # noqa: BLE001 : le démarrage du serveur ne doit jamais échouer à cause de cela
        pass


def build_description(body: SosRequest) -> str:
    if body.position is None:
        return "Alerte SOS envoyée sans position (partage GPS désactivé ou position indisponible)."
    return f"Alerte SOS envoyée depuis l'application (position : {body.position_source})."


@router.post("/sos")
def send_sos(
    body: SosRequest,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
    announce=Depends(get_announcer),
):
    now = datetime.now(timezone.utc)
    existing = repo.find_recent_new_sos(user.uid, now - DEDUP_WINDOW)
    if existing:  # même SOS déjà en attente : on renvoie le même, on n'en crée pas un autre
        return JSONResponse({"id": existing["id"], "status": "nouveau", "duplicate": True})

    alert = {
        "type": "sos",
        "status": "nouveau",
        "createdAt": now,
        "receivedAt": now,
        "position": body.position.model_dump() if body.position else None,
        "source": "app",
        "userId": user.uid,  # toujours celui du jeton, jamais celui envoyé par le client
        "imageUrl": "svg:sos:0",
        "description": build_description(body),
        "windowsConfirmed": 0,
    }
    log = {"kind": "sos", "action": "SOS reçu", "actor": user.uid, "at": now}
    alert_id = repo.create_alert(alert, log)
    hub.notify()  # prévient les administrateurs connectés en WebSocket
    announce("Nouvel SOS")  # notification push, envoyée après la réponse
    return JSONResponse({"id": alert_id, "status": "nouveau", "duplicate": False}, status_code=status.HTTP_201_CREATED)


def own_open_sos(alert_id: str, user: CurrentUser, repo: AlertRepository) -> dict:
    """Le SOS doit appartenir à l'appelant (sinon « introuvable » : on ne révèle pas qu'il existe) et ne pas être clôturé."""
    alert = repo.get_alert(alert_id)
    if alert is None or alert.get("userId") != user.uid or alert["type"] != "sos":
        raise HTTPException(404, "SOS introuvable")
    if alert["status"] == "cloture":
        raise HTTPException(409, "SOS clôturé")
    return alert


@router.patch("/sos/{alert_id}")
def set_situation(
    alert_id: str,
    body: SituationUpdate,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
):
    alert = own_open_sos(alert_id, user, repo)
    if alert.get("situation") != body.situation:
        log = {"kind": "situation", "action": f"Situation déclarée : {SITUATION_LABEL[body.situation]}", "actor": user.uid,
               "at": datetime.now(timezone.utc)}
        repo.update_alert(alert_id, {"situation": body.situation}, [log])
        hub.notify()
    return {"id": alert_id, "situation": body.situation}


@router.post("/sos/{alert_id}/position")
def update_position(
    alert_id: str,
    body: PositionUpdate,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
):
    """Position en direct pendant un SOS ouvert. Jamais écrite dans les logs ni dans le journal d'audit."""
    alert = own_open_sos(alert_id, user, repo)
    now = datetime.now(timezone.utc)
    if now - alert["receivedAt"] > TRACKING_MAX:
        raise HTTPException(409, "Suivi terminé (2 h après le SOS)")
    last = alert.get("positionAt")
    if last and now - last < MIN_POSITION_INTERVAL:
        return {"accepted": False}

    def iso(d: datetime) -> str:
        return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    point = body.position.model_dump()
    trail = alert.get("trail") or ([{**alert["position"], "at": iso(alert["receivedAt"])}] if alert.get("position") else [])
    trail = [*trail[-(TRAIL_MAX - 1):], {**point, "at": iso(now)}]
    repo.update_alert(alert_id, {"position": point, "positionAt": now, "trail": trail}, [])
    hub.notify()
    return {"accepted": True}
