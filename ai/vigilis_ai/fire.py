"""Détection d'incendie : règle de persistance temporelle sur les détections de feu et de fumée (aucune image gardée).

Principe (simple à expliquer) :
  1. un détecteur d'objets donne, pour chaque image, des boîtes « feu » ou « fumée » avec une confiance ;
  2. une détection isolée est fragile (lampe, reflet, soleil, vapeur) : on n'alerte que si, dans une même ZONE de l'image
     (boîtes qui se recouvrent), la détection PERSISTE : au moins `min_hits` images sur `window_s` secondes, étalées sur
     au moins `min_span_s` secondes, et que la zone ne rétrécit pas nettement (un feu stable ou qui grandit) ;
  3. une alerte par zone, puis un repos de `cooldown_s` secondes.

Seuils de confiance choisis sur la VALIDATION de D-Fire et sur des vidéos sans feu (jamais sur le test ni sur les vidéos de
démonstration) ; les autres valeurs restent des points de départ. Rien n'est validé en conditions réelles. Voir docs/INCENDIE.md.
"""
from collections import deque
from dataclasses import dataclass

CLASSES = ("fire", "smoke")  # noms des classes du détecteur (D-Fire : 0 = smoke, 1 = fire, remis dans cet ordre au chargement)


@dataclass(frozen=True)
class Detection:
    label: str                                  # "fire" ou "smoke"
    conf: float                                 # confiance 0-1
    box: tuple[float, float, float, float]      # x1, y1, x2, y2 normalisés (0-1) : indépendant de la résolution


@dataclass(frozen=True)
class FireParams:
    fire_conf: float = 0.5          # confiance minimale d'une détection de feu (choisie sur la validation D-Fire et les vidéos sans feu)
    smoke_conf: float = 0.7         # fumée : seuil strict, car brouillard et nuages bas la imitent (voir docs/INCENDIE.md)
    window_s: float = 10.0          # durée sur laquelle on cherche la persistance
    min_hits: int = 5               # images avec détection dans la même zone
    min_span_s: float = 3.0         # temps écoulé entre la première et la dernière détection de la zone
    iou_min: float = 0.3            # recouvrement minimal pour dire « même zone »
    shrink_min: float = 0.6         # aire de fin / aire de début : en dessous, la zone rétrécit (pas un feu qui s'installe)
    cooldown_s: float = 60.0        # pas de nouvelle alerte avant ce délai


@dataclass(frozen=True)
class FireEvent:
    kind: str                       # "fire" ou "smoke"
    score: float                    # confiance moyenne des détections de la zone
    hits: int                       # nombre de détections retenues
    span_s: float                   # durée couverte par ces détections


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = area(a) + area(b) - inter
    return inter / union if union > 0 else 0.0


def area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


class FireDecision:
    """Règle de décision pure (sans modèle ni image) : testable seule."""

    def __init__(self, prm: FireParams | None = None):
        self.prm = prm or FireParams()
        self._hist: deque = deque()     # (temps, [Detection retenues])
        self._last_alert = -1e18

    def _keep(self, d: Detection) -> bool:
        thr = self.prm.fire_conf if d.label == "fire" else self.prm.smoke_conf
        return d.label in CLASSES and d.conf >= thr

    def update(self, dets: list[Detection], now: float) -> FireEvent | None:
        """À appeler à chaque image analysée (même sans détection). Renvoie une alerte ou None."""
        self._hist.append((now, [d for d in dets if self._keep(d)]))
        while self._hist and now - self._hist[0][0] > self.prm.window_s:
            self._hist.popleft()
        if now - self._last_alert < self.prm.cooldown_s:
            return None
        for kind in CLASSES:
            ev = self._check(kind)
            if ev is not None:
                self._last_alert = now
                self._hist.clear()      # la même zone ne redéclenche pas à l'image suivante
                return ev
        return None

    def _check(self, kind: str) -> FireEvent | None:
        prm = self.prm
        latest = None
        for t, dets in reversed(self._hist):
            same = [d for d in dets if d.label == kind]
            if same:
                latest = max(same, key=lambda d: d.conf)
                break
        if latest is None:
            return None
        hits = []   # (temps, détection de la zone)
        for t, dets in self._hist:
            zone = [d for d in dets if d.label == kind and iou(d.box, latest.box) >= prm.iou_min]
            if zone:
                hits.append((t, max(zone, key=lambda d: d.conf)))
        if len(hits) < prm.min_hits or hits[-1][0] - hits[0][0] < prm.min_span_s:
            return None
        if len(hits) >= 2:  # le rétrécissement ne se juge qu'avec au moins deux détections
            half = len(hits) // 2
            a0 = sum(area(d.box) for _, d in hits[:half]) / half
            a1 = sum(area(d.box) for _, d in hits[half:]) / (len(hits) - half)
            if a0 > 0 and a1 / a0 < prm.shrink_min:
                return None
        score = round(sum(d.conf for _, d in hits) / len(hits), 2)
        return FireEvent(kind, score, len(hits), round(hits[-1][0] - hits[0][0], 2))


# --- Moniteur caméra : analyse à cadence réduite (le feu évolue lentement) ---

class FireMonitor:
    """Reçoit les images de la caméra, en analyse une toutes les 1/`fps` secondes avec `predict`, applique la règle de persistance."""

    def __init__(self, predict, prm: FireParams | None = None, fps: float = 1.0):
        """`predict(image_bgr)` -> liste de Detection (boîtes normalisées)."""
        self.prm = prm or FireParams()
        self.decision = FireDecision(self.prm)
        self._predict = predict
        self._period = 1.0 / fps
        self._last = -1e18
        self.last_dets: list[Detection] = []     # dernières détections (affichage)
        self.frames_done = 0

    def push(self, frame, now: float) -> list[FireEvent]:
        """À appeler à chaque image de la caméra ; l'analyse n'a lieu que si la période est écoulée. Un échec du modèle n'arrête jamais la caméra."""
        if now - self._last < self._period:
            return []
        self._last = now
        try:
            self.last_dets = list(self._predict(frame))
        except Exception:
            self.last_dets = []
        self.frames_done += 1
        ev = self.decision.update(self.last_dets, now)
        return [ev] if ev else []


def make_predictor(weights_path: str, imgsz: int = 640, conf_floor: float = 0.25):
    """Fonction `predict(frame)` prête pour FireMonitor (ultralytics chargé seulement ici). Classes : 0 = fumée, 1 = feu."""
    from ultralytics import YOLO
    model = YOLO(weights_path)
    names = {0: "smoke", 1: "fire"}

    def predict(frame):
        h, w = frame.shape[:2]
        r = model.predict(frame, imgsz=imgsz, conf=conf_floor, device="cpu", verbose=False)[0]
        return [Detection(names[int(c)], float(cf), (b[0] / w, b[1] / h, b[2] / w, b[3] / h))
                for c, cf, b in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxy.tolist())]
    return predict
