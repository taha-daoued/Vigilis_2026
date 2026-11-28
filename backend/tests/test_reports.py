"""Signalement témoin : droits, limites, conservation et décisions. Vidéos factices (quelques octets) dans un dossier temporaire."""
from datetime import datetime, timedelta, timezone

import pytest

from app import reports
from app.auth import get_verifier
from app.media import VideoStore
from app.repository import InMemoryRepository
from app.sos import get_repository
from tests.conftest import FakeVerifier, bearer


class TwoUsers(FakeVerifier):
    def verify(self, token: str) -> dict:
        if token == "tok-autre":
            return {"uid": "u9", "email": "autre@test", "role": "user"}
        return super().verify(token)

MP4 = b"\x00\x00\x00\x18ftypisom" + b"0" * 100
WEBM = b"\x1a\x45\xdf\xa3" + b"0" * 100
BODY = {"declaredType": "violence", "position": {"lat": 34.74, "lng": 10.76}, "trainingConsent": False}


@pytest.fixture
def ctx(client, tmp_path):
    client.app.dependency_overrides[get_verifier] = lambda: TwoUsers()
    repo, store = InMemoryRepository(), VideoStore(tmp_path / "videos")
    client.app.dependency_overrides[get_repository] = lambda: repo
    client.app.dependency_overrides[reports.get_video_store] = lambda: store
    return client, repo, store


def create(client, token="tok-user", **extra):
    return client.post("/reports", json={**BODY, **extra}, headers=bearer(token))


def upload(client, report_id, data=MP4, token="tok-user"):
    return client.put(f"/reports/{report_id}/video", content=data, headers={**bearer(token), "Content-Type": "video/mp4"})


def watch(client, report_id, token="tok-admin"):
    return client.get(f"/reports/{report_id}/video", headers=bearer(token))


def review(client, report_id, verdict, token="tok-admin", **extra):
    return client.patch(f"/reports/{report_id}/review", json={"verdict": verdict, **extra}, headers=bearer(token))


def test_report_appears_before_the_video_arrives(ctx):
    client, repo, _ = ctx
    r = create(client)
    assert r.status_code == 201
    a = repo.alerts[r.json()["id"]]
    assert a["source"] == "temoin" and a["userId"] == "u1" and a["hasVideo"] is False and a["trainingConsent"] is False
    assert repo.logs[0]["kind"] == "signalement"
    assert watch(client, r.json()["id"]).status_code == 404


def test_client_cannot_force_fields(ctx):
    client, _, _ = ctx
    for extra in ({"userId": "x"}, {"status": "cloture"}, {"declaredType": "sos"}, {"declaredType": "enlevement"}, {"deferred": True}):
        assert create(client, **extra).status_code == 422
    assert client.post("/reports", json=BODY).status_code == 401


def test_three_reports_per_hour_and_per_account(ctx):
    client, repo, _ = ctx
    assert [create(client).status_code for _ in range(4)] == [201, 201, 201, 429]
    assert create(client, "tok-autre").status_code == 201
    for a in repo.alerts.values():
        a["receivedAt"] -= timedelta(hours=2)
    assert create(client).status_code == 201


def test_only_the_admin_watches_and_each_view_is_journaled(ctx):
    client, repo, _ = ctx
    rid = create(client).json()["id"]
    assert upload(client, rid, WEBM).status_code == 200
    assert repo.alerts[rid]["videoMime"] == "video/webm"  # d'après le contenu, pas l'en-tête
    assert watch(client, rid, "tok-user").status_code == 403  # même l'auteur
    assert client.get(f"/reports/{rid}/video").status_code == 401
    r = watch(client, rid)
    assert r.status_code == 200 and r.content == WEBM and r.headers["cache-control"] == "no-store"
    assert [l["kind"] for l in repo.logs].count("video_consultee") == 1


def test_upload_rules(ctx, monkeypatch):
    client, repo, store = ctx
    rid = create(client).json()["id"]
    assert upload(client, rid, token="tok-autre").status_code == 404
    assert upload(client, rid, b"ceci n'est pas une video du tout").status_code == 415
    monkeypatch.setattr(reports, "MAX_BYTES", 50)
    assert upload(client, rid).status_code == 413
    assert repo.alerts[rid]["hasVideo"] is False and list(store.root.glob("*")) == []  # aucun fichier partiel
    monkeypatch.setattr(reports, "MAX_BYTES", 1000)
    assert upload(client, rid).status_code == 200
    assert upload(client, rid).status_code == 409  # une seule vidéo
    late = create(client).json()["id"]
    repo.alerts[late]["receivedAt"] -= timedelta(minutes=11)
    assert upload(client, late).status_code == 409


def test_video_is_deleted_after_seven_days_without_consent(ctx):
    client, _, store = ctx
    plain = create(client).json()["id"]
    kept = create(client, trainingConsent=True).json()["id"]
    upload(client, plain), upload(client, kept)
    later = datetime.now(timezone.utc) + timedelta(days=8)
    assert store.purge(later) == 1
    assert store.get(plain, later) is None and store.get(kept, later) is not None


def test_withdrawing_consent_restores_the_ordinary_retention(ctx):
    client, repo, store = ctx
    rid = create(client, trainingConsent=True).json()["id"]
    upload(client, rid)
    url = f"/reports/{rid}/consent"
    assert client.patch(url, json={"trainingConsent": False}, headers=bearer("tok-autre")).status_code == 404
    assert client.patch(url, json={"trainingConsent": True}, headers=bearer("tok-user")).status_code == 422  # retrait seulement
    assert client.patch(url, json={"trainingConsent": False}, headers=bearer("tok-user")).status_code == 200
    assert repo.alerts[rid]["trainingConsent"] is False and repo.alerts[rid]["videoExpiresAt"] is not None
    assert store.purge(datetime.now(timezone.utc) + timedelta(days=8)) == 1


def test_review_confirm_correct_and_false_alert(ctx):
    client, repo, _ = ctx
    rid = create(client).json()["id"]
    assert review(client, rid, "confirme", "tok-user").status_code == 403
    assert review(client, rid, "corrige").status_code == 422
    assert review(client, rid, "corrige", type="violence").status_code == 422  # identique au type déclaré
    assert review(client, rid, "corrige", type="chute").status_code == 200
    a = repo.alerts[rid]
    assert a["type"] == "chute" and a["declaredType"] == "violence" and a["status"] == "nouveau"  # les deux informations restent
    assert review(client, rid, "fausse_alerte").status_code == 200
    assert a["status"] == "cloture" and a["resolution"] == "fausse_alerte"
    assert [l["kind"] for l in repo.logs][-3:] == ["verification", "cloture", "resolution"]
    assert review(client, "inconnu", "confirme").status_code == 404


def test_identifiers_cannot_escape_the_video_folder(ctx):
    _, _, store = ctx
    for bad in ("../x", "a/b", "", "a.b"):
        with pytest.raises(ValueError):
            store.get(bad, datetime.now(timezone.utc))


AI = {"X-API-Key": "cle-de-test"}
RESULT = {"status": "terminee", "videoS": 12.0, "tookS": 20.5,
          "results": [{"kind": "violence", "level": "rien", "score": 0.1, "detail": "0 fenêtre sur 4"},
                      {"kind": "incendie", "level": "detecte", "score": 0.8, "detail": "feu"}]}


def test_ai_routes_need_the_key(ctx):
    client, _, _ = ctx
    rid = create(client).json()["id"]
    for call in (client.get("/reports/pending-analysis", headers=bearer("tok-admin")),
                 client.get(f"/reports/{rid}/video/ai", headers=bearer("tok-admin")),
                 client.post(f"/reports/{rid}/analysis", json=RESULT, headers={"X-API-Key": "mauvaise"})):
        assert call.status_code == 401


def test_ai_gets_pending_videos_and_its_opinion_never_decides(ctx):
    client, repo, _ = ctx
    rid = create(client).json()["id"]
    assert client.get("/reports/pending-analysis", headers=AI).json() == []  # pas encore de vidéo
    upload(client, rid)
    assert client.get("/reports/pending-analysis", headers=AI).json() == [{"id": rid, "declaredType": "violence"}]
    assert client.get(f"/reports/{rid}/video/ai", headers=AI).content == MP4
    assert client.post(f"/reports/{rid}/analysis", json=RESULT, headers=AI).status_code == 200
    a = repo.alerts[rid]
    assert a["analysis"]["results"][1]["level"] == "detecte"
    assert a["type"] == "violence" and a["status"] == "nouveau" and "verdict" not in a  # l'IA ne change rien d'autre
    assert repo.logs[-1]["kind"] == "analyse_ia" and "Incendie détecté" in repo.logs[-1]["action"]
    assert client.get("/reports/pending-analysis", headers=AI).json() == []


def test_a_failed_analysis_is_not_retried_and_bad_payloads_are_refused(ctx):
    client, repo, _ = ctx
    rid = create(client).json()["id"]
    upload(client, rid)
    for bad in ({"status": "terminee", "type": "chute"}, {"status": "ok"},
                {"status": "terminee", "results": [{"kind": "vol", "level": "rien", "detail": ""}]}):
        assert client.post(f"/reports/{rid}/analysis", json=bad, headers=AI).status_code == 422
    assert client.post(f"/reports/{rid}/analysis", json={"status": "echec"}, headers=AI).status_code == 200
    assert client.get("/reports/pending-analysis", headers=AI).json() == []
    assert client.post("/reports/inconnu/analysis", json=RESULT, headers=AI).status_code == 404
