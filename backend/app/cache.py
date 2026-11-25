"""Copie en mémoire des alertes et du journal, tenue à jour par des écoutes Firestore.

Pourquoi : le tableau de bord interroge le backend toutes les 2,5 s. Sans copie, chaque interrogation relit jusqu'à 200 alertes
et 500 lignes de journal dans Firestore. L'offre gratuite (Spark) limite les lectures à 50 000 par jour : mesuré sur ce projet,
un seul tableau de bord ouvert épuise ce quota en quelques minutes (erreur « 429 Quota exceeded », écritures et lectures en
timeout). Avec la copie, les alertes sont lues une fois au démarrage, puis seules les modifications sont facturées (une lecture
par document modifié). Les requêtes du tableau de bord sont servies depuis la mémoire.

Les écritures passent toujours par Firestore ; la copie est mise à jour tout de suite (écriture traversante), puis confirmée par
l'écoute. Si l'écoute ne démarre pas, on retombe sur les lectures directes, comme avant (plus lent et plus coûteux, mais correct).
Une alerte d'un utilisateur (liste « Mes alertes ») reste lue directement : elle ne porte que sur ses propres documents.
"""
import logging
import threading
import time
from datetime import datetime
from typing import Callable, Protocol

log = logging.getLogger("app.cache")

Change = tuple[str, str, dict | None]  # ("added" | "modified" | "removed", identifiant, données ou None)
RETRY_AFTER_S = 60.0  # nouvel essai de démarrage de l'écoute après un échec


class ChangeSource(Protocol):
    def start(self, on_alerts: Callable[[list[Change]], None], on_logs: Callable[[list[Change]], None]) -> None:
        """Démarre les écoutes et rend la main quand l'état initial est reçu ; lève une exception en cas d'échec."""


class CachedRepository:
    def __init__(self, inner, source: ChangeSource, alerts_limit: int = 200, logs_limit: int = 500, clock=time.monotonic):
        self.inner, self.source, self.alerts_limit, self.logs_limit, self._clock = inner, source, alerts_limit, logs_limit, clock
        self._lock = threading.Lock()
        self._start_lock = threading.Lock()
        self._alerts: dict[str, dict] = {}
        self._logs: dict[str, dict] = {}
        self._started = False
        self._failed_at: float | None = None

    # -- démarrage de l'écoute -------------------------------------------------------------------------------------------
    def _ready(self) -> bool:
        if self._started:
            return True
        with self._start_lock:
            if self._started:
                return True
            if self._failed_at is not None and self._clock() - self._failed_at < RETRY_AFTER_S:
                return False
            try:
                self.source.start(lambda ch: self._apply(self._alerts, ch), lambda ch: self._apply(self._logs, ch))
            except Exception:  # noqa: BLE001 : quel que soit l'échec, on retombe sur les lectures directes
                log.exception("écoute Firestore indisponible : lectures directes (plus coûteuses)")
                self._failed_at = self._clock()
                return False
            self._started = True
            return True

    def _apply(self, store: dict[str, dict], changes: list[Change]) -> None:
        with self._lock:
            for kind, doc_id, data in changes:
                if kind == "removed" or data is None:
                    store.pop(doc_id, None)
                else:
                    store[doc_id] = dict(data)

    # -- lectures --------------------------------------------------------------------------------------------------------
    def _recent(self) -> list[dict]:
        with self._lock:
            return [{"id": i, **a} for i, a in self._alerts.items()]

    def list_alerts(self, uid: str | None, limit: int = 200) -> list[dict]:
        if uid is not None or not self._ready():
            return self.inner.list_alerts(uid, limit)
        return sorted(self._recent(), key=lambda a: a["receivedAt"], reverse=True)[:limit]

    def list_logs(self, limit: int = 500) -> list[dict]:
        if not self._ready():
            return self.inner.list_logs(limit)
        with self._lock:
            rows = [{"id": i, **l} for i, l in self._logs.items()]
        return sorted(rows, key=lambda l: l["at"], reverse=True)[:limit]

    def find_recent_new_sos(self, uid: str, since: datetime) -> dict | None:
        if not self._ready():
            return self.inner.find_recent_new_sos(uid, since)
        for a in self._recent():
            if a.get("userId") == uid and a["type"] == "sos" and a["status"] == "nouveau" and a["receivedAt"] >= since:
                return a
        return None

    def find_recent_detection(self, camera_id: str, alert_type: str, since: datetime) -> dict | None:
        if not self._ready():
            return self.inner.find_recent_detection(camera_id, alert_type, since)
        for a in self._recent():
            if a.get("cameraId") == camera_id and a["type"] == alert_type and a["status"] == "nouveau" and a["receivedAt"] >= since:
                return a
        return None

    def find_open_event(self, camera_id: str, alert_type: str, event_id: str) -> dict | None:
        if not self._ready():
            return self.inner.find_open_event(camera_id, alert_type, event_id)
        for a in self._recent():
            if a.get("eventId") == event_id and a.get("cameraId") == camera_id and a["type"] == alert_type and a["status"] != "cloture":
                return a
        return None

    def get_alert(self, alert_id: str) -> dict | None:
        return self.inner.get_alert(alert_id)  # une lecture par modification : toujours à jour

    # -- écritures (toujours dans Firestore, puis mise à jour immédiate de la copie) -------------------------------------
    def create_alert(self, alert: dict, log_row: dict) -> str:
        alert_id = self.inner.create_alert(alert, log_row)
        if self._started:
            self._apply(self._alerts, [("added", alert_id, alert)])
        return alert_id

    def update_alert(self, alert_id: str, fields: dict, logs: list[dict]) -> None:
        self.inner.update_alert(alert_id, fields, logs)
        if self._started:
            with self._lock:
                if alert_id in self._alerts:
                    self._alerts[alert_id].update(fields)


class FirestoreChangeSource:
    """Écoutes Firestore (on_snapshot) sur les 200 alertes et les 500 lignes de journal les plus récentes."""

    def __init__(self, settings, alerts_limit: int = 200, logs_limit: int = 500, wait_s: float = 20.0):
        self.settings, self.alerts_limit, self.logs_limit, self.wait_s = settings, alerts_limit, logs_limit, wait_s
        self._watches: list = []

    def start(self, on_alerts, on_logs) -> None:
        from google.cloud.firestore_v1 import Query

        from app.repository import FirestoreRepository

        db = FirestoreRepository(self.settings)._db()
        first = {"alerts": threading.Event(), "logs": threading.Event()}

        def callback(handler, name):
            def _cb(docs, changes, read_time):
                handler([(c.type.name.lower(), c.document.id, None if c.type.name == "REMOVED" else c.document.to_dict())
                         for c in changes])
                first[name].set()
            return _cb

        alerts_q = db.collection("alerts").order_by("receivedAt", direction=Query.DESCENDING).limit(self.alerts_limit)
        logs_q = db.collection("alert_logs").order_by("at", direction=Query.DESCENDING).limit(self.logs_limit)
        self._watches = [alerts_q.on_snapshot(callback(on_alerts, "alerts")), logs_q.on_snapshot(callback(on_logs, "logs"))]
        deadline = time.monotonic() + self.wait_s
        for name, ev in first.items():
            if not ev.wait(max(0.0, deadline - time.monotonic())):
                for w in self._watches:
                    w.unsubscribe()
                self._watches = []
                raise TimeoutError(f"écoute « {name} » : état initial non reçu en {self.wait_s:.0f} s")
