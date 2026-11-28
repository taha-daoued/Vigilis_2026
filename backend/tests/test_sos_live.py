"""Situation déclarée et position en direct d'un SOS."""
from datetime import datetime, timedelta, timezone

import pytest

from app.repository import InMemoryRepository
from app.sos import TRAIL_MAX, get_repository
from tests.conftest import bearer

POS = {"lat": 34.74, "lng": 10.76}
NEW = {"lat": 34.75, "lng": 10.77}


def sos(uid="u1", age=timedelta(0), **extra):
    at = datetime.now(timezone.utc) - age
    return {"type": "sos", "status": "nouveau", "userId": uid, "position": POS, "createdAt": at, "receivedAt": at, **extra}


@pytest.fixture
def ctx(client):
    repo = InMemoryRepository()
    repo.alerts = {"mine": sos(), "other": sos("u9"), "closed": sos(status="cloture"), "old": sos(age=timedelta(hours=3)),
                   "cam": {**sos(), "type": "chute"}}
    client.app.dependency_overrides[get_repository] = lambda: repo
    return client, repo


def situation(client, alert_id, value="braquage", token="tok-user"):
    return client.patch(f"/sos/{alert_id}", json={"situation": value}, headers=bearer(token))


def move(client, alert_id, position=NEW, token="tok-user"):
    return client.post(f"/sos/{alert_id}/position", json={"position": position}, headers=bearer(token))


def test_situation_is_saved_and_journaled_once(ctx):
    client, repo = ctx
    assert situation(client, "mine", "enlevement").status_code == 200
    assert situation(client, "mine", "enlevement").status_code == 200  # même choix : rien de plus
    assert repo.alerts["mine"]["situation"] == "enlevement"
    assert [(l["kind"], l["action"]) for l in repo.logs] == [("situation", "Situation déclarée : Enlèvement")]
    assert situation(client, "mine", "suivi").status_code == 200 and len(repo.logs) == 2


@pytest.mark.parametrize("call", [situation, move])
def test_only_the_owner_of_an_open_sos(ctx, call):
    client, repo = ctx
    assert call(client, "other").status_code == 404
    assert call(client, "cam").status_code == 404
    assert call(client, "inconnu").status_code == 404
    assert call(client, "closed").status_code == 409
    assert call(client, "mine", token="tok-admin").status_code == 404  # l'admin ne déplace pas un utilisateur
    assert repo.logs == [] and repo.alerts["mine"]["position"] == POS


def test_anonymous_and_invalid_values_are_refused(ctx):
    client, _ = ctx
    assert client.patch("/sos/mine", json={"situation": "braquage"}).status_code == 401
    assert client.post("/sos/mine/position", json={"position": NEW}).status_code == 401
    assert situation(client, "mine", "autre").status_code == 422
    assert move(client, "mine", {"lat": 95, "lng": 0}).status_code == 422


def test_position_moves_keeps_a_trail_and_stays_out_of_the_journal(ctx):
    client, repo = ctx
    assert move(client, "mine").json() == {"accepted": True}
    a = repo.alerts["mine"]
    assert a["position"] == NEW and [p["lat"] for p in a["trail"]] == [34.74, 34.75] and a["trail"][1]["at"].endswith("Z")
    assert move(client, "mine").json() == {"accepted": False}  # trop rapproché
    assert repo.logs == []
    listed = next(i for i in client.get("/incidents", headers=bearer("tok-admin")).json() if i["id"] == "mine")
    assert listed["positionAt"].endswith("Z") and len(listed["trail"]) == 2


def test_trail_is_bounded_and_tracking_stops_after_two_hours(ctx):
    client, repo = ctx
    repo.alerts["mine"]["trail"] = [{**POS, "at": "2026-11-27T12:00:00Z"}] * TRAIL_MAX
    assert move(client, "mine").status_code == 200 and len(repo.alerts["mine"]["trail"]) == TRAIL_MAX
    assert move(client, "old").status_code == 409
