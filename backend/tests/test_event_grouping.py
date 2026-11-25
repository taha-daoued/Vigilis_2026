"""Regroupement des détections d'un même événement : une bagarre qui dure = un seul incident (contrat rétrocompatible)."""
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_detections import BODY, KEY, make_client

EVT = "evt-0123456789ab"


def post(client, **extra):
    return client.post("/incidents", json={**BODY, **extra}, headers=KEY)


@pytest.fixture
def ctx():
    return make_client()


def test_old_clients_without_event_id_are_unchanged(ctx):
    client, repo = ctx
    first, second = post(client), post(client)
    assert first.status_code == 201 and second.json()["duplicate"] is True  # doublon sous 30 s, comme avant
    assert len(repo.alerts) == 1 and "eventId" not in next(iter(repo.alerts.values()))


def test_first_detection_with_event_id_creates_the_incident_with_the_event_fields(ctx):
    client, repo = ctx
    r = post(client, eventId=EVT, durationS=12.5)
    assert r.status_code == 201 and r.json()["duplicate"] is False
    a = repo.alerts[r.json()["id"]]
    assert a["eventId"] == EVT and a["detectionsCount"] == 1 and a["durationS"] == 12.5 and a["lastDetectedAt"]


def test_a_continuing_event_updates_one_incident_instead_of_creating_new_ones(ctx):
    client, repo = ctx
    first = post(client, eventId=EVT, score=0.80, windowsConfirmed=2, durationS=10)
    second = post(client, eventId=EVT, score=0.95, windowsConfirmed=4, durationS=75)
    third = post(client, eventId=EVT, score=0.70, windowsConfirmed=1, durationS=140)
    assert second.status_code == third.status_code == 200
    assert second.json()["id"] == third.json()["id"] == first.json()["id"]
    assert second.json()["updated"] is True and second.json()["duplicate"] is False
    assert len(repo.alerts) == 1
    a = repo.alerts[first.json()["id"]]
    assert a["score"] == 0.95  # score maximal, jamais abaissé par une détection plus faible
    assert a["windowsConfirmed"] == 4 and a["durationS"] == 140 and a["detectionsCount"] == 3
    assert [l["kind"] for l in repo.logs] == ["detection"] * 3
    assert "3 détections" in repo.logs[-1]["action"]


def test_an_update_never_changes_status_or_assignment(ctx):
    client, repo = ctx
    first = post(client, eventId=EVT)
    repo.alerts[first.json()["id"]].update(status="en_cours", assignedTo="admin@x.org")
    r = post(client, eventId=EVT, score=0.99)
    assert r.json()["status"] == "en_cours"
    a = repo.alerts[first.json()["id"]]
    assert a["status"] == "en_cours" and a["assignedTo"] == "admin@x.org" and a["score"] == 0.99


def test_two_separate_events_make_two_incidents(ctx):
    client, repo = ctx
    first = post(client, eventId=EVT)
    repo.alerts[first.json()["id"]]["receivedAt"] -= timedelta(minutes=5)  # le premier événement est bien terminé
    second = post(client, eventId="evt-ffffffffffff")
    assert second.status_code == 201 and second.json()["id"] != first.json()["id"]
    assert len(repo.alerts) == 2


def test_the_same_event_id_on_another_camera_is_not_merged(ctx):
    client, repo = ctx
    first = post(client, eventId=EVT, cameraId="cam-1")
    second = post(client, eventId=EVT, cameraId="cam-2")
    assert second.status_code == 201 and second.json()["id"] != first.json()["id"]
    assert len(repo.alerts) == 2


def test_a_closed_incident_is_not_reopened_by_the_same_event(ctx):
    client, repo = ctx
    first = post(client, eventId=EVT)
    repo.alerts[first.json()["id"]].update(status="cloture", receivedAt=datetime.now(timezone.utc) - timedelta(minutes=2))
    again = post(client, eventId=EVT)
    assert again.status_code == 201 and again.json()["id"] != first.json()["id"]
    assert repo.alerts[first.json()["id"]]["status"] == "cloture"  # la clôture de l'administrateur est respectée


def test_after_a_backend_outage_a_later_update_creates_the_incident(ctx):
    """La première détection a été perdue (backend coupé, envoi abandonné) : la suivante, avec le même événement, crée l'incident."""
    client, repo = ctx
    r = post(client, eventId=EVT, durationS=130, windowsConfirmed=3)
    assert r.status_code == 201
    a = repo.alerts[r.json()["id"]]
    assert a["durationS"] == 130 and a["detectionsCount"] == 1


@pytest.mark.parametrize("bad", [{"eventId": "court"}, {"eventId": "avec espace 123456"}, {"eventId": "x" * 65}, {"durationS": -1},
                                 {"durationS": 90000}, {"durationS": float("nan")}])
def test_invalid_event_fields_are_refused(ctx, bad):
    client, repo = ctx
    try:
        r = post(client, **bad)
    except ValueError:  # NaN n'est pas du JSON valide : le client de test refuse déjà d'envoyer
        return
    assert r.status_code == 422 and repo.alerts == {}


def test_unknown_fields_are_still_refused(ctx):
    client, repo = ctx
    assert post(client, eventId=EVT, status="cloture").status_code == 422
    assert repo.alerts == {}
