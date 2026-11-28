"""Modèles des requêtes. Le client ne peut envoyer QUE ce qui est listé : le reste est refusé."""
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class LatLng(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lng: float = Field(ge=-180, le=180, allow_inf_nan=False)


class SosRequest(BaseModel):
    # extra=forbid : impossible d'imposer userId, status, createdAt... depuis le navigateur
    model_config = ConfigDict(extra="forbid")
    position: LatLng | None = None  # None = l'utilisateur a révoqué son GPS (« sans position »)
    position_source: str = Field(default="GPS", alias="positionSource", min_length=1, max_length=40)


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["nouveau", "en_cours", "cloture"]
    resolution: Literal["confirme", "fausse_alerte"] | None = None


class DetectionRequest(BaseModel):
    """Corps envoyé par le service IA (jamais par un navigateur) : seulement ce que la caméra sait."""
    model_config = ConfigDict(extra="forbid")
    type: Literal["violence", "chute", "vol", "incendie"]  # le SOS ne passe pas par ici
    score: float = Field(ge=0, le=1, allow_inf_nan=False)
    position: LatLng  # position de la caméra
    camera_id: str = Field(alias="cameraId", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    description: str = Field(min_length=1, max_length=300)
    windows_confirmed: int = Field(alias="windowsConfirmed", ge=1, le=1000)
    detected_at: datetime | None = Field(default=None, alias="detectedAt")  # heure de l'événement filmé
    # Facultatifs (rétrocompatibles) : un événement qui dure envoie plusieurs détections avec le même eventId ; le backend les
    # regroupe en un seul incident (score maximal, durée et nombre de détections mis à jour) au lieu d'en créer un par minute.
    event_id: str | None = Field(default=None, alias="eventId", pattern=r"^[A-Za-z0-9_-]{8,64}$")
    duration_s: float | None = Field(default=None, alias="durationS", ge=0, le=86400, allow_inf_nan=False)  # durée de l'événement jusqu'ici


class LogQuery(BaseModel):
    """Page demandée du journal. Envoyée dans le corps (POST) : l'acteur (un e-mail) et la recherche n'apparaissent pas dans les logs d'accès."""
    model_config = ConfigDict(extra="forbid")
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=25, alias="pageSize", ge=1, le=100)
    order: Literal["desc", "asc"] = "desc"
    actor: str | None = Field(default=None, max_length=254)
    kind: str | None = Field(default=None, max_length=40)
    incident_type: Literal["violence", "chute", "sos", "vol", "incendie", "autre"] | None = Field(default=None, alias="incidentType")
    incident_id: str | None = Field(default=None, alias="incidentId", max_length=128)
    since: AwareDatetime | None = None
    until: AwareDatetime | None = None
    q: str | None = Field(default=None, max_length=80)


class SituationUpdate(BaseModel):
    """Ce que l'utilisateur précise après son SOS (facultatif)."""
    model_config = ConfigDict(extra="forbid")
    situation: Literal["braquage", "enlevement", "suivi"]


class PositionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: LatLng

WitnessType = Literal["incendie", "violence", "chute", "vol", "autre"]


class ReportRequest(BaseModel):
    """Signalement par un témoin : la nature qu'il déclare, sa position (facultative) et son accord d'entraînement."""
    model_config = ConfigDict(extra="forbid")
    declared_type: WitnessType = Field(alias="declaredType")
    position: LatLng | None = None
    training_consent: bool = Field(default=False, alias="trainingConsent")  # jamais accordé par défaut
    # « direct » : filmé à l'instant, c'est une alerte. « differe » : témoignage après coup, non urgent.
    timing: Literal["direct", "differe"] = "direct"
    incident_date: date | None = Field(default=None, alias="incidentDate")  # déclarée par le témoin
    note: str | None = Field(default=None, max_length=200)  # raison ou précisions, lue par l'administrateur seulement

    @model_validator(mode="after")
    def check_date(self):
        if self.timing == "direct":
            if self.incident_date is not None:
                raise ValueError("pas de date pour un signalement en direct")
        elif self.incident_date is None:
            raise ValueError("date de l'incident obligatoire pour un témoignage après coup")
        else:  # un jour de marge : le témoin peut être en avance sur l'heure UTC
            latest = datetime.now(timezone.utc).date() + timedelta(days=1)
            if not date(2000, 1, 1) <= self.incident_date <= latest:
                raise ValueError("date de l'incident impossible")
        return self


class ReportReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Literal["confirme", "corrige", "fausse_alerte"]
    type: WitnessType | None = None


class ConsentWithdrawal(BaseModel):
    """On ne peut que retirer son accord, jamais l'ajouter après coup depuis cette route."""
    model_config = ConfigDict(extra="forbid")
    training_consent: Literal[False] = Field(alias="trainingConsent")


class AnalysisItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["incendie", "violence", "chute"]
    level: Literal["detecte", "indice", "rien", "indisponible"]
    score: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    detail: str = Field(max_length=200)


class AnalysisResult(BaseModel):
    """Avis du service IA sur la vidéo d'un témoin : jamais une décision."""
    model_config = ConfigDict(extra="forbid")
    status: Literal["terminee", "echec"]
    results: list[AnalysisItem] = Field(default_factory=list, max_length=3)
    video_s: float | None = Field(default=None, alias="videoS", ge=0, le=600, allow_inf_nan=False)
    took_s: float | None = Field(default=None, alias="tookS", ge=0, le=3600, allow_inf_nan=False)
