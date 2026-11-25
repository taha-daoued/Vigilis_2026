"""Calibration des probabilités par mise à l'échelle de température (Guo et al., 2017).

Un modèle est bien calibré si, parmi les clips qu'il note 0,8, environ 80 % sont réellement violents. Un modèle affiné très
longtemps est souvent trop sûr de lui (probabilités proches de 0 ou de 1 même quand il se trompe). La mise à l'échelle de
température divise la différence des deux logits par un nombre T > 0 : T > 1 adoucit les probabilités, T < 1 les durcit.
Comme l'opération est strictement croissante, le classement des clips ne change pas : l'AUC reste identique, seuls le sens des
probabilités et le choix d'un seuil changent. T est ajusté sur la validation uniquement.

Entrée : la probabilité de la classe « violence » (rendue en 3 ou 4 décimales dans les fichiers de résultats), d'où un
écrêtage à EPS pour éviter les logits infinis.
"""
import numpy as np
from scipy.optimize import minimize_scalar

EPS = 1e-4  # les probabilités enregistrées sont arrondies : 0,0000 ou 1,0000 ne sont pas des certitudes


def logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def apply_temperature(p, temperature: float) -> np.ndarray:
    """Probabilité recalibrée : sigmoïde(logit(p) / T)."""
    if temperature <= 0:
        raise ValueError("la température doit être strictement positive")
    return 1.0 / (1.0 + np.exp(-logit(p) / temperature))


def nll(p, y) -> float:
    """Log-vraisemblance négative moyenne (plus bas = mieux)."""
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y) -> float:
    """Erreur quadratique moyenne entre la probabilité et l'étiquette (plus bas = mieux)."""
    return float(np.mean((np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2))


def reliability_bins(p, y, n_bins: int = 10) -> list[dict]:
    """Une ligne par intervalle de probabilité : effectif, probabilité moyenne annoncée, fréquence réelle de violence."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    idx = np.minimum((p * n_bins).astype(int), n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = idx == b
        rows.append({"bin": b, "low": b / n_bins, "high": (b + 1) / n_bins, "n": int(m.sum()),
                     "confidence": float(p[m].mean()) if m.any() else None,
                     "frequency": float(y[m].mean()) if m.any() else None})
    return rows


def ece(p, y, n_bins: int = 10) -> float:
    """Erreur de calibration attendue : écart moyen, pondéré par l'effectif, entre probabilité annoncée et fréquence réelle."""
    n = len(p)
    return float(sum(r["n"] / n * abs(r["confidence"] - r["frequency"]) for r in reliability_bins(p, y, n_bins) if r["n"]))


def fit_temperature(p, y) -> float:
    """Température qui minimise la log-vraisemblance négative sur (p, y). À appeler sur la validation seulement."""
    z, y = logit(p), np.asarray(y, dtype=float)

    def loss(log_t: float) -> float:
        return nll(1.0 / (1.0 + np.exp(-z / np.exp(log_t))), y)

    res = minimize_scalar(loss, bounds=(np.log(0.05), np.log(50.0)), method="bounded")
    return float(np.exp(res.x))
