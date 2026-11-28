"""Analyse des vidéos de témoins : règles et circuit avec le backend, sans modèle réel."""
from pathlib import Path

import cv2
import httpx
import numpy as np

from vigilis_ai.fire import Detection
from vigilis_ai.witness import analyse, analyse_fire, analyse_violence, process_pending, read_video, windows

IMG = np.zeros((48, 64, 3), np.uint8)


def clip(seconds):
    return [(k / 10, IMG) for k in range(int(seconds * 10) + 1)]


def test_windows():
    assert windows(3.0) == [(0.0, 3.0)]
    assert [w[0] for w in windows(10.0)] == [0.0, 2.5, 5.0]


def probs(values):
    it = iter(values)
    return lambda frames: (len(frames) == 16) and next(it)


def test_violence_needs_two_windows_in_a_row():
    assert analyse_violence(clip(10), probs([0.9, 0.8, 0.1]), 0.5)["level"] == "detecte"
    weak = analyse_violence(clip(10), probs([0.9, 0.1, 0.9]), 0.5)
    assert weak["level"] == "indice" and weak["score"] == 0.9
    assert analyse_violence(clip(10), probs([0.1, 0.2, 0.1]), 0.5)["level"] == "rien"
    assert analyse_violence(clip(3), probs([0.9]), 0.5)["level"] == "detecte"  # une seule fenêtre possible


def test_fire_levels_follow_the_persistence_rule():
    flame = Detection("fire", 0.8, (0.2, 0.2, 0.5, 0.5))
    assert analyse_fire(clip(10), lambda f: [flame])["level"] == "detecte"
    seen = iter([True] + [False] * 20)
    once = analyse_fire(clip(10), lambda f: [flame] if next(seen) else [])
    assert once["level"] == "indice" and once["score"] == 0.8
    assert analyse_fire(clip(10), lambda f: [Detection("fire", 0.2, flame.box)])["level"] == "rien"


def make_video(path: Path, seconds=2, fps=10):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (64, 48))
    for _ in range(seconds * fps):
        out.write(IMG)
    out.release()


def test_reads_a_real_file_and_a_missing_model_does_not_stop_the_others(tmp_path):
    video = tmp_path / "v.mp4"
    make_video(video)
    frames = read_video(str(video))
    assert 15 <= len(frames) <= 21 and 1.5 <= frames[-1][0] <= 2.1
    out = analyse(str(video), {"incendie": lambda f: [], "violence": None, "chute": lambda: (lambda f: [])})
    assert out["status"] == "terminee"
    assert {r["kind"]: r["level"] for r in out["results"]} == {"incendie": "rien", "violence": "indisponible", "chute": "rien"}
    broken = tmp_path / "x.mp4"
    broken.write_bytes(b"pas une video")
    assert analyse(str(broken), {})["status"] == "echec"


def test_worker_sends_a_result_and_always_deletes_its_copy():
    posted, copies = [], []

    def server(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("pending-analysis"):
            return httpx.Response(200, json=[{"id": "a", "declaredType": "violence"}, {"id": "b", "declaredType": "chute"}])
        if request.url.path.endswith("/video/ai"):
            return httpx.Response(200, content=b"octets")
        posted.append((request.url.path, request.read()))
        return httpx.Response(200, json={})

    def fake_analyse(path):
        copies.append(Path(path))
        assert Path(path).read_bytes() == b"octets"
        if len(copies) == 2:
            raise RuntimeError("illisible")
        return {"status": "terminee", "results": []}

    with httpx.Client(transport=httpx.MockTransport(server)) as http:
        assert process_pending(http, "http://test", fake_analyse) == 2
    assert [p for p, _ in posted] == ["/reports/a/analysis", "/reports/b/analysis"]
    assert b"echec" in posted[1][1]
    assert not any(c.exists() for c in copies)
