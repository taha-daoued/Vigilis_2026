"""WebSocket /ws : seuls les administrateurs authentifiés reçoivent le signal « changed » (aucune donnée d'alerte)."""
import json
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.auth import get_verifier
from app.config import Settings, get_settings
from app.main import create_app
from app.realtime import RealtimeHub
from app.repository import InMemoryRepository
from app.sos import get_repository
from tests.conftest import FakeVerifier, bearer

KEY = {"X-API-Key": "cle-de-test"}
ORIGIN = {"origin": "http://localhost:5173"}
DETECTION = {"type": "violence", "score": 0.91, "position": {"lat": 6.52, "lng": 3.37}, "cameraId": "cam-1",
             "description": "Mouvements brusques détectés", "windowsConfirmed": 3, "eventId": "evt-12345678"}


@pytest.fixture
def ctx():
    repo = InMemoryRepository()
    app = create_app()
    app.dependency_overrides[get_verifier] = lambda: FakeVerifier()
    app.dependency_overrides[get_settings] = lambda: Settings(ai_api_key="cle-de-test", allowed_origins="http://localhost:5173")
    app.dependency_overrides[get_repository] = lambda: repo
    with TestClient(app) as client:
        yield client, app.state.hub


def connect(client, token="tok-admin", origin=ORIGIN):
    """Ouvre le WebSocket et envoie le jeton dans le premier message, comme le navigateur."""
    ws = client.websocket_connect("/ws", headers=origin)
    session = ws.__enter__()
    session.send_text(json.dumps({"type": "auth", "token": token}))
    return ws, session


def expect_closed(session, code=1008):
    with pytest.raises(WebSocketDisconnect) as info:
        session.receive_text()
    assert info.value.code == code


def test_admin_is_accepted_and_told_when_ready(ctx):
    client, hub = ctx
    ws, session = connect(client)
    try:
        assert json.loads(session.receive_text()) == {"type": "ready"}
        assert hub.count == 1
    finally:
        ws.__exit__(None, None, None)


@pytest.mark.parametrize("token", ["tok-user", "tok-sans-role", "tok-role-bizarre", "mauvais", ""])
def test_everyone_but_an_admin_is_refused(ctx, token):
    client, hub = ctx
    ws, session = connect(client, token)
    try:
        expect_closed(session)
        assert hub.count == 0
    finally:
        ws.__exit__(None, None, None)


def test_first_message_must_be_a_valid_auth_message(ctx):
    client, hub = ctx
    for bad in ["pas du json", json.dumps({"type": "autre", "token": "tok-admin"}), json.dumps(["tok-admin"]), json.dumps({"type": "auth"})]:
        with client.websocket_connect("/ws", headers=ORIGIN) as session:
            session.send_text(bad)
            expect_closed(session)
    assert hub.count == 0


def test_silent_client_is_closed_after_the_timeout(ctx, monkeypatch):
    client, hub = ctx
    monkeypatch.setattr("app.realtime.AUTH_TIMEOUT_S", 0.2)
    with client.websocket_connect("/ws", headers=ORIGIN) as session:
        expect_closed(session)
    assert hub.count == 0


def test_a_foreign_origin_is_refused_even_with_an_admin_token(ctx):
    client, hub = ctx
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "http://site-malveillant.example"}):
            pass
    assert hub.count == 0


def test_a_client_without_origin_header_still_needs_a_valid_token(ctx):
    client, _ = ctx
    ws, session = connect(client, "tok-user", origin={})
    try:
        expect_closed(session)
    finally:
        ws.__exit__(None, None, None)


def test_message_carries_no_alert_data(ctx):
    client, _ = ctx
    ws, session = connect(client)
    try:
        session.receive_text()  # ready
        assert client.post("/incidents", json=DETECTION, headers=KEY).status_code == 201
        msg = session.receive_text()
        assert json.loads(msg) == {"type": "changed"}
        assert "6.52" not in msg and "cam-1" not in msg
    finally:
        ws.__exit__(None, None, None)


def test_detection_merge_sos_and_status_change_each_send_a_signal(ctx):
    client, _ = ctx
    ws, session = connect(client)
    try:
        session.receive_text()  # ready
        r = client.post("/incidents", json=DETECTION, headers=KEY)  # création
        incident_id = r.json()["id"]
        assert json.loads(session.receive_text())["type"] == "changed"
        client.post("/incidents", json=DETECTION, headers=KEY)  # même événement : fusion
        assert json.loads(session.receive_text())["type"] == "changed"
        client.post("/sos", json={"position": None, "positionSource": "test"}, headers=bearer("tok-user"))  # SOS
        assert json.loads(session.receive_text())["type"] == "changed"
        client.patch(f"/incidents/{incident_id}", json={"status": "en_cours"}, headers=bearer("tok-admin"))  # statut
        assert json.loads(session.receive_text())["type"] == "changed"
    finally:
        ws.__exit__(None, None, None)


def test_no_signal_when_nothing_changed(ctx):
    """Un SOS en double et une route refusée ne changent rien : aucun signal."""
    client, _ = ctx
    client.post("/sos", json={"position": None, "positionSource": "test"}, headers=bearer("tok-user"))
    ws, session = connect(client)
    try:
        session.receive_text()  # ready
        assert client.post("/sos", json={"position": None, "positionSource": "test"}, headers=bearer("tok-user")).json()["duplicate"] is True
        assert client.post("/incidents", json=DETECTION, headers={"X-API-Key": "mauvaise"}).status_code == 401
        assert client.patch("/incidents/inconnu", json={"status": "en_cours"}, headers=bearer("tok-admin")).status_code == 404
        # le signal suivant doit venir de ce vrai changement, pas des essais ci-dessus
        client.post("/incidents", json=DETECTION, headers=KEY)
        assert json.loads(session.receive_text())["type"] == "changed"
    finally:
        ws.__exit__(None, None, None)


def test_two_admins_both_receive_the_signal(ctx):
    client, hub = ctx
    ws1, s1 = connect(client)
    ws2, s2 = connect(client)
    try:
        s1.receive_text(), s2.receive_text()
        assert hub.count == 2
        client.post("/incidents", json=DETECTION, headers=KEY)
        assert json.loads(s1.receive_text())["type"] == "changed"
        assert json.loads(s2.receive_text())["type"] == "changed"
    finally:
        ws1.__exit__(None, None, None)
        ws2.__exit__(None, None, None)


def test_a_closed_client_is_removed_and_the_others_keep_working(ctx):
    client, hub = ctx
    ws1, s1 = connect(client)
    ws2, s2 = connect(client)
    try:
        s1.receive_text(), s2.receive_text()
        ws1.__exit__(None, None, None)  # le premier administrateur ferme son onglet
        deadline = time.monotonic() + 2
        while hub.count != 1 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert hub.count == 1
        assert client.post("/incidents", json=DETECTION, headers=KEY).status_code == 201
        assert json.loads(s2.receive_text())["type"] == "changed"
    finally:
        ws2.__exit__(None, None, None)


def test_connection_limit(monkeypatch):
    repo = InMemoryRepository()
    app = create_app()
    app.state.hub = RealtimeHub(max_clients=1)
    app.dependency_overrides[get_verifier] = lambda: FakeVerifier()
    app.dependency_overrides[get_settings] = lambda: Settings(ai_api_key="cle-de-test")
    app.dependency_overrides[get_repository] = lambda: repo
    with TestClient(app) as client:
        ws1, s1 = connect(client)
        try:
            s1.receive_text()
            ws2, s2 = connect(client)
            try:
                expect_closed(s2, code=1013)
            finally:
                ws2.__exit__(None, None, None)
        finally:
            ws1.__exit__(None, None, None)


def test_notify_without_clients_does_nothing():
    RealtimeHub().notify()  # ne lève pas d'exception
