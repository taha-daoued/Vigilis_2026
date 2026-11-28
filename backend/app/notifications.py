"""Notifications push aux administrateurs (Firebase Cloud Messaging).

Un administrateur enregistre son appareil (POST /devices). À chaque nouvelle alerte, le serveur lui envoie un message court,
APRÈS avoir répondu à la requête : un échec d'envoi ne bloque ni ne ralentit jamais un SOS. Le message ne contient ni nom,
ni position (il s'affiche sur un écran verrouillé). Les jetons d'appareil ne sont jamais écrits dans les logs.
"""
import logging
from collections.abc import Callable
from typing import Protocol

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth import CurrentUser, require_admin, require_user
from app.config import Settings

router = APIRouter()
logger = logging.getLogger("app")
BODY = "Ouvrez Vigilis pour voir l'alerte."


class DeviceStore(Protocol):
    def add(self, uid: str, token: str) -> None: ...
    def remove(self, uid: str, token: str) -> None: ...
    def all(self) -> list[tuple[str, str]]: ...


class InMemoryDevices:
    """Pour les tests : aucun accès à Firebase."""

    def __init__(self):
        self.tokens: dict[str, set[str]] = {}

    def add(self, uid, token):
        self.tokens.setdefault(uid, set()).add(token)

    def remove(self, uid, token):
        self.tokens.get(uid, set()).discard(token)

    def all(self):
        return [(uid, t) for uid, tokens in self.tokens.items() for t in sorted(tokens)]


class FirestoreDevices:
    """Champ « fcmTokens » du document users/{uid}. Seul le serveur écrit (voir firestore.rules)."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def _users(self):
        from firebase_admin import firestore

        from app.firebase_app import init_firebase

        return firestore.client(init_firebase(self.settings)).collection("users")

    def add(self, uid, token):
        from firebase_admin import firestore

        self._users().document(uid).set({"fcmTokens": firestore.ArrayUnion([token])}, merge=True)

    def remove(self, uid, token):
        from firebase_admin import firestore

        self._users().document(uid).set({"fcmTokens": firestore.ArrayRemove([token])}, merge=True)

    def all(self):
        return [(doc.id, t) for doc in self._users().stream() for t in (doc.to_dict() or {}).get("fcmTokens", [])]


class Push(Protocol):
    def is_admin(self, uid: str) -> bool: ...
    def send(self, tokens: list[str], title: str, body: str) -> list[str]: ...


class FcmPush:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _app(self):
        from app.firebase_app import init_firebase

        return init_firebase(self.settings)

    def is_admin(self, uid):
        from firebase_admin import auth

        user = auth.get_user(uid, app=self._app())
        return not user.disabled and (user.custom_claims or {}).get("role") == "admin"

    def send(self, tokens, title, body):
        """Envoie le message et renvoie les jetons qui n'existent plus (à supprimer)."""
        from firebase_admin import messaging

        message = messaging.MulticastMessage(
            tokens=tokens,
            data={"title": title, "body": body, "url": "/admin"},
            webpush=messaging.WebpushConfig(headers={"Urgency": "high", "TTL": "600"}),
        )
        result = messaging.send_each_for_multicast(message, app=self._app())
        gone = (messaging.UnregisteredError, messaging.SenderIdMismatchError)
        logger.info("notification envoyée : %d réussie(s), %d échec(s)", result.success_count, result.failure_count)
        return [t for t, r in zip(tokens, result.responses) if isinstance(r.exception, gone)]


class Notifier:
    def __init__(self, devices: DeviceStore, push: Push):
        self.devices = devices
        self.push = push

    def notify_admins(self, title: str, body: str = BODY) -> None:
        try:
            owners: dict[str, list[str]] = {}  # jeton -> comptes qui l'ont enregistré
            admins: dict[str, bool] = {}
            for uid, token in self.devices.all():
                if uid not in admins:
                    admins[uid] = self.push.is_admin(uid)  # un rôle retiré ne reçoit plus rien
                if admins[uid]:
                    owners.setdefault(token, []).append(uid)
            if not owners:
                return
            for token in self.push.send(list(owners)[:500], title, body):
                for uid in owners[token]:
                    self.devices.remove(uid, token)
        except Exception as error:  # noqa: BLE001 : la notification ne doit jamais faire échouer autre chose
            logger.warning("notification impossible (%s)", type(error).__name__)


def get_announcer(request: Request, background: BackgroundTasks) -> Callable[..., None]:
    """Fonction « prévenir les administrateurs », exécutée après la réponse. Sans effet dans les tests (notifier absent)."""
    notifier: Notifier | None = request.app.state.notifier

    def announce(title: str, body: str = BODY) -> None:
        if notifier:
            background.add_task(notifier.notify_admins, title, body)

    return announce


class Device(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=4096, pattern=r"^\S+$")


@router.post("/devices", status_code=204)
def register_device(body: Device, request: Request, user: CurrentUser = Depends(require_admin)):
    request.app.state.devices.add(user.uid, body.token)


@router.delete("/devices", status_code=204)
def remove_device(body: Device, request: Request, user: CurrentUser = Depends(require_user)):
    request.app.state.devices.remove(user.uid, body.token)  # seulement dans SON compte
