"""Signalement par un témoin : courte vidéo + nature déclarée. L'administrateur regarde et décide.

Deux envois : d'abord la fiche (l'alerte apparaît tout de suite chez l'admin), puis la vidéo. La position et la nature sont dans
le corps de la requête, jamais dans l'adresse. Aucune analyse IA à ce stade et aucun envoi à un service externe.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse

from app.audit import TYPE_LABEL
from app.auth import CurrentUser, require_admin, require_ai_key, require_user
from app.config import Settings, get_settings
from app.incidents import apply_status, serialize
from app.media import NotVideo, TooLarge, VideoStore
from app.models import AnalysisResult, ConsentWithdrawal, ReportRequest, ReportReview
from app.notifications import get_announcer
from app.realtime import RealtimeHub, get_hub
from app.repository import AlertRepository
from app.sos import get_repository

router = APIRouter()
MAX_BYTES = 30 * 1024 * 1024
MAX_PER_HOUR = 3
RETENTION = timedelta(days=7)  # sans accord d'entraînement
UPLOAD_WINDOW = timedelta(minutes=10)
LEVEL_LABEL = {"detecte": "détecté", "indice": "indice faible", "rien": "non détecté", "indisponible": "indisponible"}
VERDICT_LABEL = {"confirme": "confirmé", "corrige": "type corrigé", "fausse_alerte": "fausse alerte"}


def videos_dir(settings: Settings) -> Path:
    return Path(settings.videos_dir) if settings.videos_dir else Path(__file__).resolve().parent.parent / "data" / "videos"


def get_video_store(settings: Settings = Depends(get_settings)) -> VideoStore:
    return VideoStore(videos_dir(settings))


def find_report(report_id: str, repo: AlertRepository, owner: str | None = None) -> dict:
    """Un signalement témoin ; avec owner, seulement le sien (sinon « introuvable » : on ne révèle pas qu'il existe)."""
    alert = repo.get_alert(report_id)
    if alert is None or alert.get("source") != "temoin" or (owner is not None and alert.get("userId") != owner):
        raise HTTPException(404, "Signalement introuvable")
    return alert


def entry(kind: str, action: str, actor: str, at: datetime) -> dict:
    return {"kind": kind, "action": action, "actor": actor, "at": at}


@router.post("/reports")
def create_report(
    body: ReportRequest,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
    announce=Depends(get_announcer),
):
    now = datetime.now(timezone.utc)
    recent = [a for a in repo.list_alerts(user.uid) if a.get("source") == "temoin" and a["receivedAt"] >= now - timedelta(hours=1)]
    if len(recent) >= MAX_PER_HOUR:
        raise HTTPException(429, f"Limite de {MAX_PER_HOUR} signalements par heure atteinte. En cas de danger, utilisez le SOS.")
    deferred = body.timing == "differe"
    label = TYPE_LABEL[body.declared_type]
    day = body.incident_date.strftime("%d/%m/%Y") if deferred else None
    # Après coup, la position actuelle du témoin n'est pas celle de l'incident : refusée ici, quoi qu'envoie le client.
    position = None if deferred or body.position is None else body.position.model_dump()
    alert = {
        "type": body.declared_type,
        "status": "nouveau",
        "createdAt": now,
        "receivedAt": now,
        "position": position,
        "source": "temoin",
        "userId": user.uid,
        "imageUrl": f"svg:{body.declared_type}:0",
        "description": (f"Témoignage après coup : {label}, incident daté du {day} (déclaré, non vérifié). Non urgent."
                        if deferred else f"Signalement témoin : {label} (déclaré, non vérifié)."),
        "windowsConfirmed": 0,
        "declaredType": body.declared_type,
        "trainingConsent": body.training_consent,
        "hasVideo": False,
    }
    if deferred:
        alert["deferred"] = True
        alert["incidentDate"] = body.incident_date.isoformat()
    if body.note and body.note.strip():
        alert["note"] = body.note.strip()
    report_id = repo.create_alert(alert, entry("signalement", "Signalement témoin reçu", user.uid, now))
    hub.notify()
    if deferred:  # le message cite la nature et la date, jamais la précision libre ni une position
        announce(f"Témoignage après coup : {label}", f"Incident daté du {day}. Non urgent, sans position.")
    else:
        announce("Nouveau signalement témoin")
    return JSONResponse({"id": report_id}, status_code=status.HTTP_201_CREATED)


@router.put("/reports/{report_id}/video")
async def upload_video(
    report_id: str,
    request: Request,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    store: VideoStore = Depends(get_video_store),
    hub: RealtimeHub = Depends(get_hub),
):
    alert = await run_in_threadpool(find_report, report_id, repo, user.uid)
    now = datetime.now(timezone.utc)
    if alert.get("hasVideo"):
        raise HTTPException(409, "Une vidéo a déjà été reçue pour ce signalement")
    if now - alert["receivedAt"] > UPLOAD_WINDOW:
        raise HTTPException(409, "Délai d'envoi de la vidéo dépassé")
    store.purge(now)
    expires = None if alert.get("trainingConsent") else alert["receivedAt"] + RETENTION
    try:
        size, mime = await store.save(report_id, request.stream(), MAX_BYTES, expires)
    except TooLarge:
        raise HTTPException(413, "Vidéo trop lourde (30 Mo au maximum)") from None
    except NotVideo:
        raise HTTPException(415, "Format non reconnu (MP4, MOV ou WebM)") from None
    fields = {"hasVideo": True, "videoMime": mime, "videoSize": size, "videoExpiresAt": expires}
    await run_in_threadpool(repo.update_alert, report_id, fields, [entry("signalement", "Vidéo reçue", user.uid, now)])
    hub.notify()
    return {"id": report_id, "size": size}


@router.get("/reports/{report_id}/video")
def watch_video(
    report_id: str,
    admin: CurrentUser = Depends(require_admin),
    repo: AlertRepository = Depends(get_repository),
    store: VideoStore = Depends(get_video_store),
):
    """Administrateur seulement. Chaque consultation est inscrite au journal."""
    find_report(report_id, repo)
    now = datetime.now(timezone.utc)
    found = store.get(report_id, now)
    if found is None:
        raise HTTPException(404, "Vidéo indisponible (pas encore reçue, ou supprimée après le délai de conservation)")
    repo.update_alert(report_id, {"lastViewedAt": now}, [entry("video_consultee", "Vidéo consultée", admin.email or admin.uid, now)])
    path, mime = found
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.patch("/reports/{report_id}/review")
def review_report(
    report_id: str,
    body: ReportReview,
    admin: CurrentUser = Depends(require_admin),
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
):
    """Confirmer, corriger le type ou déclarer une fausse alerte (qui clôture l'incident)."""
    alert = find_report(report_id, repo)
    actor, now = admin.email or admin.uid, datetime.now(timezone.utc)
    if body.verdict == "corrige" and (body.type is None or body.type == alert["declaredType"]):
        raise HTTPException(422, "Choisissez un type différent du type déclaré")
    fields: dict = {"verdict": body.verdict, "reviewedBy": actor, "reviewedAt": now}
    action = f"Vérification : {VERDICT_LABEL[body.verdict]}"
    if body.verdict == "corrige":
        fields["type"] = body.type
        action += f" ({TYPE_LABEL[body.type]})"
    elif body.verdict == "confirme":
        fields["type"] = alert["declaredType"]
    logs = [entry("verification", action, actor, now)]
    if body.verdict == "fausse_alerte" and alert["status"] != "cloture":
        closing, closing_logs = apply_status(alert, "cloture", "fausse_alerte", actor, now)
        fields.update(closing)
        logs += closing_logs
    repo.update_alert(report_id, fields, logs)
    hub.notify()
    return serialize({**alert, **fields})


@router.patch("/reports/{report_id}/consent")
def withdraw_consent(
    report_id: str,
    body: ConsentWithdrawal,
    user: CurrentUser = Depends(require_user),
    repo: AlertRepository = Depends(get_repository),
    store: VideoStore = Depends(get_video_store),
    hub: RealtimeHub = Depends(get_hub),
):
    """Le témoin retire son accord d'entraînement : la vidéo reprend le délai de conservation ordinaire."""
    alert = find_report(report_id, repo, user.uid)
    if alert.get("trainingConsent"):
        now = datetime.now(timezone.utc)
        expires = alert["receivedAt"] + RETENTION
        repo.update_alert(report_id, {"trainingConsent": False, "videoExpiresAt": expires},
                          [entry("consentement", "Accord d'entraînement retiré", user.uid, now)])
        store.set_expiry(report_id, expires)
        store.purge(now)
        hub.notify()
    return {"id": report_id, "trainingConsent": False}


# ---- service IA (clé API) : il vient chercher les vidéos, les analyse sur la même machine et rend un avis -------------------

@router.get("/reports/pending-analysis", dependencies=[Depends(require_ai_key)])
def pending_analysis(repo: AlertRepository = Depends(get_repository), store: VideoStore = Depends(get_video_store)):
    """Signalements dont la vidéo attend un avis, les plus anciens d'abord. Rien d'autre que l'identifiant et la nature déclarée."""
    now = datetime.now(timezone.utc)
    rows = [a for a in repo.list_alerts(None)
            if a.get("source") == "temoin" and a.get("hasVideo") and not a.get("analysis") and store.get(a["id"], now)]
    return [{"id": a["id"], "declaredType": a["declaredType"]} for a in sorted(rows, key=lambda a: a["receivedAt"])]


@router.get("/reports/{report_id}/video/ai", dependencies=[Depends(require_ai_key)])
def video_for_ai(report_id: str, repo: AlertRepository = Depends(get_repository), store: VideoStore = Depends(get_video_store)):
    find_report(report_id, repo)
    found = store.get(report_id, datetime.now(timezone.utc))
    if found is None:
        raise HTTPException(404, "Vidéo indisponible")
    return FileResponse(found[0], media_type=found[1], headers={"Cache-Control": "no-store"})


@router.post("/reports/{report_id}/analysis", dependencies=[Depends(require_ai_key)])
def save_analysis(
    report_id: str,
    body: AnalysisResult,
    repo: AlertRepository = Depends(get_repository),
    hub: RealtimeHub = Depends(get_hub),
):
    """Enregistre l'avis. Ne change JAMAIS le type, le statut ou la décision de l'administrateur."""
    find_report(report_id, repo)
    now = datetime.now(timezone.utc)
    analysis = {**body.model_dump(by_alias=True), "at": now.isoformat().replace("+00:00", "Z")}
    if body.status == "echec":
        action = "Analyse IA impossible"
    else:
        action = "Analyse IA : " + ", ".join(f"{TYPE_LABEL[r.kind]} {LEVEL_LABEL[r.level]}" for r in body.results)
    repo.update_alert(report_id, {"analysis": analysis}, [entry("analyse_ia", action, "service-ia", now)])
    hub.notify()
    return {"id": report_id}
