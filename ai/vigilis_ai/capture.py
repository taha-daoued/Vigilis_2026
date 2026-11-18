"""Lecture de la webcam sans retard : toujours l'image la plus récente, jamais une image périmée.

Problème mesuré (reports/data/latency_camera.json) : le pilote de la webcam (MSMF) garde environ 32 images (plus d'une
seconde) en attente quand le traitement (pose, ~0,2 à 0,8 s par image) est plus lent que la caméra (30 images/s). `read()`
rend alors la plus ancienne : tout ce que l'on voit et détecte a plus d'une seconde de retard.
Solution : un fil lit la caméra en continu et ne garde que la dernière image ; `read()` rend cette image (en attendant
qu'une nouvelle soit arrivée si on a déjà traité la précédente). Réservé aux caméras : un fichier vidéo doit être lu
image par image, sans en sauter.
"""
import threading
import time

import cv2


class LatestFrameReader:
    def __init__(self, cap: "cv2.VideoCapture"):
        self._cap = cap
        self._cond = threading.Condition()
        self._frame = None
        self._seq = 0          # numéro de la dernière image reçue
        self._served = 0       # numéro de la dernière image rendue à l'appelant
        self._t_grab = 0.0
        self._ok = True
        self._stop = False
        self.dropped = 0       # images périmées écartées (mesure du retard évité)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop:
            ok, frame = self._cap.read()
            with self._cond:
                self._ok = bool(ok)
                if ok:
                    self._frame, self._seq, self._t_grab = frame, self._seq + 1, time.monotonic()
                self._cond.notify_all()
            if not ok:
                time.sleep(0.05)

    def read(self, timeout: float = 2.0):
        """(ok, image la plus récente). Attend une image plus récente que la précédente, au plus `timeout` secondes."""
        with self._cond:
            end = time.monotonic() + timeout
            while self._seq == self._served and not self._stop:
                left = end - time.monotonic()
                if left <= 0:
                    return False, None
                self._cond.wait(left)
            self.dropped += max(0, self._seq - self._served - 1)
            self._served = self._seq
            return self._frame is not None, self._frame

    @property
    def age_s(self) -> float:
        """Âge de la dernière image rendue (secondes depuis sa lecture)."""
        return time.monotonic() - self._t_grab

    def isOpened(self) -> bool:  # noqa: N802 (même nom que cv2.VideoCapture)
        return self._cap.isOpened()

    def get(self, prop):
        return self._cap.get(prop)

    def release(self) -> None:
        self._stop = True
        self._thread.join(timeout=2.0)
        self._cap.release()
