"""Analyse des vidéos envoyées par des témoins : un AVIS pour l'administrateur, jamais une décision.

Le service tourne sur la même machine que le backend : il demande les vidéos en attente, les analyse avec les modèles du
projet et renvoie un résumé. Rien n'est envoyé à un service externe ; la copie temporaire est effacée après l'analyse.

Mêmes règles que l'analyse caméra (aucun seuil nouveau) :
  - violence : fenêtres de 5 s (pas de 2,5 s), seuil du modèle choisi, « détecté » si 2 fenêtres de suite (1 si la vidéo
    n'en contient qu'une) ;
  - incendie : 1 image/s, règle de persistance de fire.py ;
  - chute : règles de pose, immobilité de 5 s (réglage de l'essai en caméra fixe).
Aucun de ces modèles n'a été évalué sur des vidéos filmées à la main par un témoin.

Lancement (depuis ai/) :
  python -m vigilis_ai.witness                 # surveille le backend (ai/.env : adresse et clé)
  python -m vigilis_ai.witness --file v.mp4    # analyse un fichier local et affiche le résultat, sans backend
"""
import argparse
import json
import logging
import os
import tempfile
import time
from pathlib import Path

import cv2
import httpx
import numpy as np

from vigilis_ai.fall import FallDetector, FallParams
from vigilis_ai.fire import FireDecision, FireParams
from vigilis_ai.violence import AI_DIR, N_FRAMES

log = logging.getLogger("vigilis_ai.witness")
WINDOW_S, STEP_S = 5.0, 2.5
KEEP_FPS = 10.0   # assez pour la pose ; borne la mémoire
MAX_S = 20.0      # les vidéos de témoin font 15 s au plus
FALL_CONFIRM_S = 5.0


def read_video(path: str) -> list[tuple[float, np.ndarray]]:
    """[(instant en secondes, image)] à environ 10 images/s. Les instants viennent du fichier (WebM : cadence annoncée peu fiable)."""
    cap = cv2.VideoCapture(path)
    frames, fps = [], cap.get(cv2.CAP_PROP_FPS)
    fps = fps if 1 <= fps <= 240 else 30.0
    n, next_t = 0, 0.0
    while cap.isOpened():
        ok, frame = cap.read()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t <= 0 and n > 0:
            t = n / fps
        n += 1
        if t > MAX_S:
            break
        if t + 1e-6 >= next_t:
            frames.append((t, frame))
            next_t = t + 1.0 / KEEP_FPS
    cap.release()
    return frames


def windows(duration: float) -> list[tuple[float, float]]:
    """Fenêtres de 5 s tous les 2,5 s ; une seule fenêtre pour une vidéo plus courte."""
    if duration <= WINDOW_S:
        return [(0.0, duration)]
    starts = np.arange(0.0, duration - WINDOW_S + 1e-6, STEP_S)
    return [(float(s), float(s) + WINDOW_S) for s in starts]


def analyse_violence(frames, predict, threshold: float) -> dict:
    probs = []
    for start, end in windows(frames[-1][0]):
        part = [f for t, f in frames if start - 1e-6 <= t <= end + 1e-6]
        if part:
            probs.append(float(predict([part[int(i)] for i in np.linspace(0, len(part) - 1, N_FRAMES)])))
    above = [p >= threshold for p in probs]
    needed = min(2, len(probs))
    run = best = 0
    for a in above:
        run = run + 1 if a else 0
        best = max(best, run)
    level = "detecte" if best >= needed else "indice" if any(above) else "rien"
    return {"kind": "violence", "level": level, "score": round(max(probs), 3),
            "detail": f"{sum(above)} fenêtre(s) sur {len(probs)} au-dessus du seuil {threshold:g} ; probabilité max {max(probs):.2f}"}


def analyse_fire(frames, predict, prm: FireParams | None = None) -> dict:
    prm = prm or FireParams()
    decision = FireDecision(prm)
    seen = total = 0
    best, event, next_t = 0.0, None, 0.0
    for t, frame in frames:
        if t + 1e-6 < next_t:
            continue
        next_t = t + 1.0
        dets = predict(frame)
        kept = [d for d in dets if d.conf >= (prm.fire_conf if d.label == "fire" else prm.smoke_conf)]
        total += 1
        if kept:
            seen += 1
            best = max(best, max(d.conf for d in kept))
        event = decision.update(dets, t) or event
    level = "detecte" if event else "indice" if seen else "rien"
    what = "" if not event else f" ({'feu' if event.kind == 'fire' else 'fumée'} persistant)"
    return {"kind": "incendie", "level": level, "score": round(best, 3) if seen else None,
            "detail": f"feu ou fumée sur {seen} image(s) sur {total}{what}"}


def analyse_fall(frames, estimate) -> dict:
    detector = FallDetector(FallParams(confirm_s=FALL_CONFIRM_S))
    events, with_person = [], 0
    for t, frame in frames:
        persons = estimate(frame)
        with_person += bool(persons)
        h, w = frame.shape[:2]
        events += detector.update(persons, t, (w, h))
    score = max((e.score for e in events), default=None)
    return {"kind": "chute", "level": "detecte" if events else "rien", "score": score,
            "detail": f"{len(events)} chute(s) avec immobilité de {FALL_CONFIRM_S:g} s ; personne visible sur {with_person} image(s) sur {len(frames)}"}


def analyse(path: str, models: dict) -> dict:
    """`models` : {"violence": (predict, seuil), "incendie": predict, "chute": fabrique d'estimateur}. Un modèle en échec n'arrête pas les autres."""
    started = time.perf_counter()
    frames = read_video(path)
    if not frames:
        return {"status": "echec", "results": [], "tookS": round(time.perf_counter() - started, 1)}
    steps = {
        "incendie": lambda m: analyse_fire(frames, m),
        "violence": lambda m: analyse_violence(frames, *m),
        "chute": lambda m: analyse_fall(frames, m()),  # nouvel estimateur : le suivi ne doit pas passer d'une vidéo à l'autre
    }
    results = []
    for kind, run in steps.items():
        try:
            if models.get(kind) is None:
                raise LookupError("modèle absent")
            results.append(run(models[kind]))
        except Exception:  # noqa: BLE001
            log.warning("analyse %s indisponible", kind, exc_info=True)
            results.append({"kind": kind, "level": "indisponible", "score": None, "detail": "modèle indisponible sur ce poste"})
    return {"status": "terminee", "results": results, "videoS": round(frames[-1][0], 1), "tookS": round(time.perf_counter() - started, 1)}


def load_models(variant: str | None = None) -> dict:
    """Charge les modèles du projet ; ceux qui manquent sont signalés « indisponible »."""
    from vigilis_ai.fire import make_predictor as fire_predictor
    from vigilis_ai.pose import PoseEstimator
    from vigilis_ai.violence import make_predictor, resolve_violence_model

    def attempt(name, build):
        try:
            return build()
        except Exception:  # noqa: BLE001
            log.warning("modèle %s non chargé", name, exc_info=True)
            return None

    def violence():
        _, weights, threshold = resolve_violence_model(variant)
        return make_predictor(str(weights)), threshold

    def fire():
        weights = AI_DIR / "models" / "fire_yolo_n.pt"
        if not weights.is_file():
            raise FileNotFoundError(weights.name)
        return fire_predictor(str(weights))

    def pose():
        weights = AI_DIR / "models" / "yolo26n-pose.pt"
        if not weights.is_file():
            raise FileNotFoundError(weights.name)
        return lambda: PoseEstimator(str(weights)).infer

    return {"violence": attempt("violence", violence), "incendie": attempt("incendie", fire), "chute": attempt("chute", pose)}


def process_pending(http: httpx.Client, api_url: str, analyse_file) -> int:
    """Traite les vidéos en attente. La copie locale est toujours supprimée. Renvoie le nombre d'avis envoyés."""
    pending = http.get(f"{api_url}/reports/pending-analysis")
    pending.raise_for_status()
    done = 0
    for item in pending.json():
        rid = item["id"]
        fd, tmp = tempfile.mkstemp(suffix=".video", prefix="vigilis_")
        os.close(fd)
        try:
            video = http.get(f"{api_url}/reports/{rid}/video/ai")
            video.raise_for_status()
            Path(tmp).write_bytes(video.content)
            try:
                result = analyse_file(tmp)
            except Exception:  # noqa: BLE001 : une vidéo illisible ne doit pas bloquer les suivantes
                log.warning("analyse impossible", exc_info=True)
                result = {"status": "echec", "results": []}
            http.post(f"{api_url}/reports/{rid}/analysis", json=result).raise_for_status()
            done += 1
            log.info("signalement analysé en %s s", result.get("tookS", "?"))
        finally:
            Path(tmp).unlink(missing_ok=True)
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="analyse un fichier local et affiche le résultat, sans backend")
    ap.add_argument("--every", type=float, default=5.0, help="secondes entre deux demandes au backend")
    ap.add_argument("--violence-variant", choices=("A", "B"), default=None)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    from vigilis_ai.config import ConfigError, load_config, violence_variant_from_env

    cfg = None
    if not args.file:
        try:
            cfg = load_config()
        except ConfigError as e:
            raise SystemExit(str(e)) from None
    print("Chargement des modèles (quelques secondes)...")
    models = load_models(args.violence_variant or violence_variant_from_env())
    if args.file:
        print(json.dumps(analyse(args.file, models), ensure_ascii=False, indent=2))
        return
    print(f"En attente de vidéos sur {cfg.api_url} (Ctrl+C pour arrêter).")
    with httpx.Client(timeout=30.0, headers={"X-API-Key": cfg.api_key}) as http:
        while True:
            try:
                process_pending(http, cfg.api_url, lambda p: analyse(p, models))
            except httpx.HTTPError as e:
                log.warning("backend injoignable ou refus : %s", type(e).__name__)
            time.sleep(args.every)


if __name__ == "__main__":
    main()
