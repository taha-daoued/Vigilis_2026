"""LatestFrameReader : rend toujours l'image la plus récente et compte les images périmées écartées."""
import threading
import time

from vigilis_ai.capture import LatestFrameReader


class FakeCap:
    """Caméra simulée : une image numérotée toutes les `period` secondes."""
    def __init__(self, period=0.005):
        self.n, self.period, self.closed = 0, period, False

    def read(self):
        time.sleep(self.period)
        self.n += 1
        return True, self.n

    def isOpened(self):
        return True

    def get(self, prop):
        return 30.0

    def release(self):
        self.closed = True


def test_returns_a_recent_frame_not_the_oldest():
    cap = FakeCap()
    r = LatestFrameReader(cap)
    r.read()
    time.sleep(0.3)                      # traitement lent : ~60 images arrivent
    ok, frame = r.read()
    assert ok and frame >= 40            # image récente, pas la 2e
    assert r.dropped >= 30               # les images périmées ont été écartées
    r.release()
    assert cap.closed


def test_never_returns_the_same_frame_twice():
    r = LatestFrameReader(FakeCap())
    seen = [r.read()[1] for _ in range(10)]
    assert seen == sorted(set(seen))     # strictement croissant
    r.release()


def test_age_of_the_served_frame_stays_small():
    r = LatestFrameReader(FakeCap())
    r.read()
    time.sleep(0.2)
    r.read()
    assert r.age_s < 0.1
    r.release()


def test_read_times_out_when_the_camera_stops():
    class Dead(FakeCap):
        def read(self):
            time.sleep(0.01)
            return False, None

    r = LatestFrameReader(Dead())
    t = time.monotonic()
    ok, frame = r.read(timeout=0.2)
    assert not ok and frame is None and time.monotonic() - t < 1.0
    r.release()


def test_release_stops_the_thread():
    r = LatestFrameReader(FakeCap())
    r.release()
    assert threading.active_count() >= 1 and not r._thread.is_alive()
