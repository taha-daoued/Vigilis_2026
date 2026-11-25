"""Copie en mémoire des alertes : les lectures du tableau de bord ne doivent plus toucher Firestore."""
from datetime import datetime, timedelta, timezone

from app.cache import RETRY_AFTER_S, CachedRepository
from app.repository import InMemoryRepository

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)


class CountingRepo(InMemoryRepository):
    """Dépôt « Firestore » factice qui compte les lectures directes."""

    def __init__(self):
        super().__init__()
        self.reads = 0

    def list_alerts(self, uid, limit=200):
        self.reads += 1
        return super().list_alerts(uid, limit)

    def list_logs(self, limit=500):
        self.reads += 1
        return super().list_logs(limit)

    def find_recent_detection(self, camera_id, alert_type, since):
        self.reads += 1
        return super().find_recent_detection(camera_id, alert_type, since)

    def find_recent_new_sos(self, uid, since):
        self.reads += 1
        return super().find_recent_new_sos(uid, since)

    def find_open_event(self, camera_id, alert_type, event_id):
        self.reads += 1
        return super().find_open_event(camera_id, alert_type, event_id)


class FakeSource:
    """Source d'écoute factice : l'état initial est poussé au démarrage, d'autres changements ensuite."""

    def __init__(self, alerts=None, logs=None, fail=False):
        self.alerts, self.logs, self.fail, self.starts = alerts or {}, logs or {}, fail, 0
        self.on_alerts = self.on_logs = None

    def start(self, on_alerts, on_logs):
        self.starts += 1
        if self.fail:
            raise RuntimeError("écoute impossible")
        self.on_alerts, self.on_logs = on_alerts, on_logs
        on_alerts([("added", i, d) for i, d in self.alerts.items()])
        on_logs([("added", i, d) for i, d in self.logs.items()])


def alert(typ="chute", status="nouveau", age_s=5, **extra):
    return {"type": typ, "status": status, "receivedAt": NOW - timedelta(seconds=age_s), "createdAt": NOW, **extra}


def make(source, **kw):
    inner = CountingRepo()
    return CachedRepository(inner, source, **kw), inner


def test_dashboard_reads_do_not_touch_the_database_after_the_initial_load():
    src = FakeSource({"a": alert(age_s=10), "b": alert(age_s=3)}, {"l1": {"at": NOW, "action": "x"}})
    repo, inner = make(src)
    for _ in range(100):  # 100 interrogations du tableau de bord
        assert [a["id"] for a in repo.list_alerts(None)] == ["b", "a"]  # du plus récent au plus ancien
        assert [l["id"] for l in repo.list_logs()] == ["l1"]
    assert inner.reads == 0
    assert src.starts == 1


def test_changes_from_the_listener_are_reflected():
    src = FakeSource({"a": alert(status="nouveau")})
    repo, _ = make(src)
    repo.list_alerts(None)
    src.on_alerts([("modified", "a", alert(status="en_cours")), ("added", "c", alert(age_s=1)), ("removed", "zzz", None)])
    rows = {a["id"]: a for a in repo.list_alerts(None)}
    assert rows["a"]["status"] == "en_cours" and "c" in rows
    src.on_alerts([("removed", "a", None)])
    assert "a" not in {a["id"] for a in repo.list_alerts(None)}


def test_a_created_alert_is_visible_immediately_without_waiting_for_the_listener():
    repo, inner = make(FakeSource())
    repo.list_alerts(None)  # l'écoute est démarrée (avant cela, l'état initial est lu dans la base)
    new_id = repo.create_alert(alert(typ="violence", cameraId="cam-1"), {"at": NOW, "action": "Détection"})
    assert new_id in inner.alerts  # écrit dans la base
    assert [a["id"] for a in repo.list_alerts(None)] == [new_id]  # et déjà dans la copie
    assert repo.find_recent_detection("cam-1", "violence", NOW - timedelta(seconds=30))["id"] == new_id
    assert inner.reads == 0


def test_an_update_is_visible_immediately():
    repo, inner = make(FakeSource({"a": alert()}))
    repo.list_alerts(None)
    inner.alerts["a"] = alert()  # la base a aussi l'alerte
    repo.update_alert("a", {"status": "clôturé"}, [])
    assert inner.alerts["a"]["status"] == "clôturé"
    assert repo.list_alerts(None)[0]["status"] == "clôturé"


def test_deduplication_uses_the_copy_and_respects_time_type_and_status():
    src = FakeSource({"old": alert(typ="chute", cameraId="c", age_s=120), "closed": alert(typ="chute", cameraId="c", status="clôturé"),
                      "other": alert(typ="incendie", cameraId="c"), "ok": alert(typ="chute", cameraId="c", age_s=10),
                      "sos": alert(typ="sos", userId="u1", age_s=20)})
    repo, inner = make(src)
    since = NOW - timedelta(seconds=30)
    assert repo.find_recent_detection("c", "chute", since)["id"] == "ok"
    assert repo.find_recent_detection("c", "violence", since) is None
    assert repo.find_recent_detection("autre", "chute", since) is None
    assert repo.find_recent_new_sos("u1", since)["id"] == "sos"
    assert repo.find_recent_new_sos("u2", since) is None
    assert inner.reads == 0


def test_a_user_list_is_read_directly_and_only_that_users_alerts():
    repo, inner = make(FakeSource({"a": alert(userId="u1"), "b": alert(userId="u2")}))
    inner.alerts.update({"a": alert(userId="u1"), "b": alert(userId="u2")})
    assert [a["id"] for a in repo.list_alerts("u1")] == ["a"]
    assert inner.reads == 1


def test_results_are_copies_so_callers_cannot_corrupt_the_copy():
    repo, _ = make(FakeSource({"a": alert()}))
    repo.list_alerts(None)[0]["status"] = "modifié par erreur"
    assert repo.list_alerts(None)[0]["status"] == "nouveau"


def test_falls_back_to_direct_reads_when_the_listener_fails_and_retries_later():
    now = [1000.0]
    src = FakeSource(fail=True)
    repo, inner = make(src, clock=lambda: now[0])
    inner.alerts["a"] = alert()
    assert [a["id"] for a in repo.list_alerts(None)] == ["a"]  # lecture directe
    repo.list_alerts(None)
    assert inner.reads == 2 and src.starts == 1  # pas de nouvel essai tout de suite
    now[0] += RETRY_AFTER_S + 1
    src.fail = False
    repo.list_alerts(None)
    assert src.starts == 2  # nouvel essai : l'écoute démarre cette fois
    repo.list_alerts(None)
    assert inner.reads == 2  # plus de lecture directe


def test_limit_is_applied():
    repo, _ = make(FakeSource({str(i): alert(age_s=i) for i in range(10)}))
    assert len(repo.list_alerts(None, limit=3)) == 3

def test_open_event_lookup_uses_the_copy_and_ignores_closed_incidents():
    src = FakeSource({"open": alert(typ="violence", cameraId="c", eventId="evt-0123456789ab"),
                      "done": alert(typ="violence", cameraId="c", eventId="evt-closed000000", status="cloture")})
    repo, inner = make(src)
    assert repo.find_open_event("c", "violence", "evt-0123456789ab")["id"] == "open"
    assert repo.find_open_event("autre", "violence", "evt-0123456789ab") is None
    assert repo.find_open_event("c", "violence", "evt-closed000000") is None
    assert inner.reads == 0
