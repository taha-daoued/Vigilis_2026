"""Notifications push : aucun appel à Firebase (faux envoi, appareils en mémoire)."""
import pytest
from fastapi.testclient import TestClient

from app.auth import get_verifier
from app.config import Settings, get_settings
from app.main import create_app
from app.notifications import InMemoryDevices, Notifier
from app.repository import InMemoryRepository
from app.sos import get_repository
from tests.conftest import FakeVerifier, bearer

TOKEN = "appareil-de-test-0123456789"
OTHER = "autre-appareil-0123456789"


class FakePush:
    def __init__(self, admins=("a1",), gone=(), fails=False):
        self.admins, self.gone, self.fails, self.sent = set(admins), list(gone), fails, []
        self.bodies = []

    def is_admin(self, uid):
        return uid in self.admins

    def send(self, tokens, title, body):
        self.bodies.append(body)
        if self.fails:
            raise RuntimeError("FCM indisponible")
        self.sent.append((sorted(tokens), title))
        return [t for t in tokens if t in self.gone]


def make(push):
    app = create_app()
    app.dependency_overrides[get_verifier] = lambda: FakeVerifier()
    app.dependency_overrides[get_settings] = lambda: Settings(ai_api_key="cle-de-test")
    repo = InMemoryRepository()
    app.dependency_overrides[get_repository] = lambda: repo
    app.state.notifier = Notifier(app.state.devices, push)
    return TestClient(app), app.state.devices, repo


def test_tests_never_send_by_default():
    assert create_app().state.notifier is None


def test_only_an_admin_registers_a_device():
    client, devices, _ = make(FakePush())
    assert client.post("/devices", json={"token": TOKEN}).status_code == 401
    assert client.post("/devices", json={"token": TOKEN}, headers=bearer("tok-user")).status_code == 403
    assert client.post("/devices", json={"token": TOKEN}, headers=bearer("tok-admin")).status_code == 204
    assert devices.all() == [("a1", TOKEN)]


@pytest.mark.parametrize("body", [{}, {"token": "court"}, {"token": "avec des espaces dans le jeton"}, {"token": TOKEN, "uid": "a1"}])
def test_bad_device_is_rejected(body):
    client, devices, _ = make(FakePush())
    assert client.post("/devices", json=body, headers=bearer("tok-admin")).status_code == 422
    assert devices.all() == []


def test_remove_only_touches_the_caller_account():
    client, devices, _ = make(FakePush())
    devices.add("a1", TOKEN)
    client.request("DELETE", "/devices", json={"token": TOKEN}, headers=bearer("tok-user"))
    assert devices.all() == [("a1", TOKEN)]
    assert client.request("DELETE", "/devices", json={"token": TOKEN}, headers=bearer("tok-admin")).status_code == 204
    assert devices.all() == []


def test_new_sos_notifies_admins_once_without_personal_data():
    push = FakePush()
    client, devices, _ = make(push)
    devices.add("a1", TOKEN)
    body = {"position": {"lat": 6.5, "lng": 3.3}, "positionSource": "GPS"}
    assert client.post("/sos", json=body, headers=bearer("tok-user")).status_code == 201
    assert client.post("/sos", json=body, headers=bearer("tok-user")).json()["duplicate"] is True
    assert push.sent == [([TOKEN], "Nouvel SOS")]


def test_detection_and_witness_report_notify():
    push = FakePush()
    client, devices, _ = make(push)
    devices.add("a1", TOKEN)
    detection = {"type": "violence", "score": 0.9, "cameraId": "cam-1", "position": {"lat": 1, "lng": 2},
                 "description": "test", "windowsConfirmed": 2}
    assert client.post("/incidents", json=detection, headers={"X-API-Key": "cle-de-test"}).status_code == 201
    report = {"declaredType": "violence", "position": None, "trainingConsent": False}
    assert client.post("/reports", json=report, headers=bearer("tok-user")).status_code == 201
    assert [title for _, title in push.sent] == ["Détection caméra : violence", "Nouveau signalement témoin"]


def test_sos_succeeds_even_if_sending_fails():
    client, devices, repo = make(FakePush(fails=True))
    devices.add("a1", TOKEN)
    assert client.post("/sos", json={"position": None}, headers=bearer("tok-user")).status_code == 201
    assert len(repo.alerts) == 1


def test_a_former_admin_gets_nothing_and_dead_tokens_are_removed():
    devices = InMemoryDevices()
    devices.add("a1", TOKEN)
    devices.add("ancien-admin", OTHER)
    push = FakePush(gone=[TOKEN])
    Notifier(devices, push).notify_admins("Nouvel SOS")
    assert push.sent == [([TOKEN], "Nouvel SOS")]
    assert devices.all() == [("ancien-admin", OTHER)]


DEFERRED = {"declaredType": "vol", "position": {"lat": 6.5, "lng": 3.3}, "trainingConsent": True,
            "timing": "differe", "incidentDate": "2026-11-12", "note": "Scooter pris devant le magasin de M. X"}


def test_deferred_report_has_no_position_and_notifies_with_date_and_nature():
    push = FakePush()
    client, devices, repo = make(push)
    devices.add("a1", TOKEN)
    assert client.post("/reports", json=DEFERRED, headers=bearer("tok-user")).status_code == 201
    alert = next(iter(repo.alerts.values()))
    assert alert["position"] is None and alert["deferred"] is True and alert["incidentDate"] == "2026-11-12"
    assert alert["type"] == "vol" and "12/11/2026" in alert["description"] and alert["note"].startswith("Scooter")
    assert push.sent == [([TOKEN], "Témoignage après coup : Vol")]
    assert "12/11/2026" in push.bodies[0] and "M. X" not in push.bodies[0]  # la précision libre ne sort pas


@pytest.mark.parametrize("change", [{"incidentDate": None}, {"incidentDate": "2099-01-01"}, {"incidentDate": "1990-01-01"},
                                    {"incidentDate": "hier"}, {"timing": "direct"}, {"note": "x" * 201}])
def test_bad_deferred_report_is_rejected(change):
    client, _, repo = make(FakePush())
    assert client.post("/reports", json={**DEFERRED, **change}, headers=bearer("tok-user")).status_code == 422
    assert repo.alerts == {}
