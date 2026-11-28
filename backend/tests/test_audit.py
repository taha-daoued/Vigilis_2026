"""Pagination et filtres du journal d'audit."""
from datetime import datetime, timedelta, timezone

import pytest

from app.repository import InMemoryRepository
from app.sos import get_repository
from tests.conftest import bearer

T0 = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


def row(kind, action, actor, minutes):
    return {"kind": kind, "action": action, "actor": actor, "at": T0 + timedelta(minutes=minutes)}


@pytest.fixture
def ctx(client):
    repo = InMemoryRepository()
    repo.alerts = {"v1": {"type": "violence", "receivedAt": T0}, "c1": {"type": "chute", "receivedAt": T0}}
    for k in range(60):  # une entrée par minute, paires sur v1 par le service IA, impaires sur c1 par l'admin
        if k % 2 == 0:
            repo.logs.append({**row("detection", "Incident détecté", "service-ia", k), "incidentId": "v1"})
        else:
            repo.logs.append({**row("prise_en_charge", "Passé en cours (assigné)", "admin@test", k), "incidentId": "c1"})
    client.app.dependency_overrides[get_repository] = lambda: repo
    return client, repo


def search(client, **body):
    r = client.post("/logs/search", json=body, headers=bearer("tok-admin"))
    assert r.status_code == 200, r.text
    return r.json()


def test_admin_only(ctx):
    client, _ = ctx
    assert client.post("/logs/search", json={}).status_code == 401
    assert client.post("/logs/search", json={}, headers=bearer("tok-user")).status_code == 403


def test_pages_are_bounded_complete_and_newest_first(ctx):
    client, _ = ctx
    first = search(client)
    assert first["total"] == 60 and first["page"] == 1 and len(first["items"]) == 25
    assert first["items"][0]["at"] == "2026-11-27T12:59:00Z"
    seen = [i["id"] for p in (1, 2, 3) for i in search(client, page=p)["items"]]
    assert len(seen) == 60 and len(set(seen)) == 60  # aucune entrée perdue ni répétée
    assert search(client, page=99)["page"] == 3  # au-delà de la fin : dernière page


def test_filters_are_applied_before_paging(ctx):
    client, _ = ctx
    assert search(client, actor="service-ia")["total"] == 30
    assert search(client, kind="prise_en_charge", pageSize=100)["total"] == 30
    assert search(client, incidentType="chute")["total"] == 30
    assert search(client, q="VIOLENCE")["total"] == 30  # le libellé du type est cherché
    assert search(client, since="2026-11-27T12:50:00Z")["total"] == 10
    assert search(client, until="2026-11-27T12:09:00Z")["total"] == 10
    assert search(client, q="introuvable") == {"items": [], "total": 0, "page": 1, "pageSize": 25, "actors": ["admin@test", "service-ia"]}


def test_incident_history_in_order_with_resolution_after_closing(ctx):
    client, repo = ctx
    repo.logs += [{**row("resolution", "Résolution : Confirmé", "admin@test", 90), "incidentId": "v1"},
                  {**row("cloture", "Clôturé", "admin@test", 90), "incidentId": "v1"}]
    h = search(client, incidentId="v1", order="asc", pageSize=100)
    assert h["total"] == 32 and [i["kind"] for i in h["items"][-2:]] == ["cloture", "resolution"]


@pytest.mark.parametrize("body", [{"page": 0}, {"pageSize": 101}, {"order": "x"}, {"since": "2026-11-27T12:00:00"}, {"inconnu": 1}, {"q": "a" * 81}])
def test_invalid_queries_are_refused(ctx, body):
    client, _ = ctx
    assert client.post("/logs/search", json=body, headers=bearer("tok-admin")).status_code == 422
