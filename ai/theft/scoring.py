"""Règles de l'essai « vol » (sans torch, testables partout)."""
import numpy as np

# Classes du modèle (UCF-Crime) que nous comptons comme un vol.
THEFT_LABELS = ("Burglary", "Robbery", "Shoplifting", "Stealing")
THRESHOLD = 0.5  # fixé AVANT de regarder les résultats ; ne pas l'ajuster sur les vidéos d'essai
WINDOW_S, STEP_S = 5.0, 2.5  # mêmes fenêtres que la détection de violence


def theft_probability(probabilities, id2label: dict) -> float:
    """Somme des probabilités des classes de vol."""
    return float(sum(p for i, p in enumerate(probabilities) if id2label[i] in THEFT_LABELS))


def windows(total: int, fps: float) -> list[tuple[int, int]]:
    """Fenêtres [début, fin[ en images. Une vidéo courte donne une seule fenêtre ; la fin n'est jamais oubliée."""
    if total <= 0:
        raise ValueError("vidéo vide")
    size = max(1, int(round(WINDOW_S * fps)))
    step = max(1, int(round(STEP_S * fps)))
    if total <= size:
        return [(0, total)]
    starts = list(range(0, total - size + 1, step))
    if starts[-1] != total - size:
        starts.append(total - size)
    return [(s, s + size) for s in starts]


def verdict(scores) -> dict:
    """Avis sur une vidéo entière : la fenêtre la plus forte."""
    best = float(np.max(scores))
    return {"score": best, "vol": best >= THRESHOLD, "fenetres_au_dessus": int(sum(s >= THRESHOLD for s in scores)),
            "fenetres": len(scores)}
