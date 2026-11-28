"""POST /incidents : réservé au service IA (clé API). Le navigateur n'a pas le droit de créer une détection."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.audit import TYPE_LABEL
from app.auth import require_ai_key
from app.models import DetectionRequest
from app.notifications import get_announcer
from app.realtime import RealtimeHub, get_hub
from app.repository import AlertRepository
from app.sos import get_repository

router = APIRouter()
DEDUP_WINDOW = timedelta(seconds=30)  # même caméra, même type : une seule alerte ouverte
MAX_EVENT_AGE = timedelta(minutes=10)  # une heure d'événement plus ancienne est ignorée (horloge fausse ?)
MAX_FUTURE = timedelta(seconds=5)


def event_time(detected_at: datetime | None, now: datetime) -> datetime:
    """Heure de l'événement : celle du service IA si elle est plausible, sinon l'heure du serveur."""
    if detected_at is None:
        return now
    if detected_at.tzinfo is None:
        detected_at = detected_at.replace(tzinfo=timezone.utc)
    if detected_at > now + MAX_FUTURE or detected_at < now - MAX_EVENT_AGE:
        return now
    return min(detected_at, now)


def merge_into_open_incident(repo: AlertRepository, incident: dict, body: DetectionRequest, now: datetime) -> JSONResponse:
    """Nouvelle détection du même événement : score maximal, durée la plus longue, un de plus au compteur, une ligne de journal.

    Le statut (nouveau, en cours) et l'assignation ne changent pas : l'administrateur garde la main sur l'incident.
    """
    count = int(incident.get("detectionsCount") or 1) + 1
    fields = {
        "score": max(float(incident.get("score") or 0), body.score),
        "windowsConfirmed": max(int(incident.get("windowsConfirmed") or 1), body.windows_confirmed),
        "detectionsCount": count,
        "lastDetectedAt": now,
    }
    if body.duration_s is not None:
        fields["durationS"] = max(float(incident.get("durationS") or 0), body.duration_s)
    log = {"kind": "detection", "action": f"Détection répétée (score {body.score:.2f}, {count} détections du même événement)",
           "actor": "service-ia", "at": now}
    repo.update_alert(incident["id"], fields, [log])
    return JSONResponse({"id": incident["id"], "status": incident["status"], "duplicate": False, "updated": True})


@router.post("/incidents", dependencies=[Depends(require_ai_key)])
def create_detection(
    body: DetectionRequest,
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
    announce=Depends(get_announcer),
):
    now = datetime.now(timezone.utc)
    if body.event_id:  # un événement qui dure : on met à jour l'incident ouvert au lieu d'en créer un autre
        open_incident = repo.find_open_event(body.camera_id, body.type, body.event_id)
        if open_incident:
            response = merge_into_open_incident(repo, open_incident, body, now)
            hub.notify()  # prévient les administrateurs connectés en WebSocket
            return response
    existing = repo.find_recent_detection(body.camera_id, body.type, now - DEDUP_WINDOW)
    if existing:
        return JSONResponse({"id": existing["id"], "status": "nouveau", "duplicate": True})

    alert = {
        "type": body.type,
        "status": "nouveau",
        "score": body.score,
        "createdAt": event_time(body.detected_at, now),
        "receivedAt": now,
        "position": body.position.model_dump(),
        "source": "camera",
        "cameraId": body.camera_id,
        "imageUrl": f"svg:{body.type}:0",  # pas de vraie image tant que le stockage n'est pas décidé
        "description": body.description,
        "windowsConfirmed": body.windows_confirmed,
    }
    if body.event_id:
        alert["eventId"] = body.event_id
        alert["detectionsCount"] = 1
        alert["lastDetectedAt"] = now
        if body.duration_s is not None:
            alert["durationS"] = body.duration_s
    if body.type == "vol":
        alert["experimental"] = True  # module facultatif, jamais présenté comme fiable
    log = {"kind": "detection", "action": f"Détection {body.type} (score {body.score:.2f})", "actor": "service-ia", "at": now}
    alert_id = repo.create_alert(alert, log)
    hub.notify()
    announce(f"Détection caméra : {TYPE_LABEL[body.type].lower()}")  # nouvel incident seulement, pas ses mises à jour
    return JSONResponse({"id": alert_id, "status": "nouveau", "duplicate": False}, status_code=status.HTTP_201_CREATED)
