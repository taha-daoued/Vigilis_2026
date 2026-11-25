"""Configuration du service IA : ai/.env et variables d'environnement (jamais de secret dans le code)."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_ENV = Path(__file__).resolve().parent.parent / ".env"  # ai/.env, quel que soit le dossier de lancement


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    api_url: str
    api_key: str
    camera_id: str
    camera_lat: float
    camera_lng: float
    auto_location: bool = False  # CAMERA_LOCATION=auto : position lue sur le PC au démarrage (voir location.py)
    violence_model: str = "A"    # VIGILIS_VIOLENCE_MODEL : A (défaut, déployé) ou B (RLVS + AIRTLab, seuil 0,9)


VIOLENCE_VARIANTS = ("A", "B")  # doit rester identique aux clés de violence.VIOLENCE_MODELS (vérifié par un test)


def violence_variant_from_env(env_path: Path | None = None, environ: dict | None = None) -> str:
    """Variante du modèle de violence (A par défaut) lue dans ai/.env puis l'environnement. N'exige pas la clé API."""
    values = {**dotenv_values(env_path or DEFAULT_ENV), **(os.environ if environ is None else environ)}
    variant = (values.get("VIGILIS_VIOLENCE_MODEL") or "A").strip().upper()
    if variant not in VIOLENCE_VARIANTS:
        raise ConfigError(f"VIGILIS_VIOLENCE_MODEL doit valoir « A » ou « B » (reçu : {variant!r}).")
    return variant


def load_config(env_path: Path | None = None, environ: dict | None = None) -> Config:
    """Lit ai/.env puis les variables d'environnement (qui l'emportent). Échoue avec un message clair."""
    values = {**dotenv_values(env_path or DEFAULT_ENV), **(os.environ if environ is None else environ)}
    api_key = (values.get("VIGILIS_API_KEY") or "").strip()
    if not api_key:
        raise ConfigError("VIGILIS_API_KEY manquante : copiez ai/.env.example en ai/.env et renseignez la clé du backend.")
    camera_id = (values.get("CAMERA_ID") or "cam-webcam-1").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", camera_id):
        raise ConfigError("CAMERA_ID invalide : lettres, chiffres, _ . - seulement (64 caractères maximum).")
    try:
        lat, lng = float(values.get("CAMERA_LAT") or 34.7406), float(values.get("CAMERA_LNG") or 10.7603)
    except ValueError:
        raise ConfigError("CAMERA_LAT et CAMERA_LNG doivent être des nombres.") from None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ConfigError("CAMERA_LAT doit être entre -90 et 90, CAMERA_LNG entre -180 et 180.")
    auto = (values.get("CAMERA_LOCATION") or "fixed").strip().lower()
    if auto not in ("fixed", "auto"):
        raise ConfigError("CAMERA_LOCATION doit valoir « fixed » (coordonnées de ai/.env) ou « auto » (position du PC).")
    return Config(normalize_api_url(values.get("VIGILIS_API_URL") or "http://localhost:8000"), api_key, camera_id, lat, lng,
                  auto == "auto", violence_variant_from_env(env_path, values))


def normalize_api_url(url: str) -> str:
    """Retire la barre finale et remplace le nom « localhost » par 127.0.0.1.

    Sous Windows, ouvrir une connexion vers « localhost » essaie d'abord l'adresse IPv6 (::1), où le backend n'écoute pas :
    mesuré sur ce poste, cela ajoute environ 2 s à chaque nouvelle connexion (2,4 s contre 0,36 s). Les alertes sont rares et
    la connexion du client expire entre deux, donc chaque alerte paierait ces 2 s. L'adresse IPv4 explicite les évite.
    """
    return re.sub(r"^(https?://)localhost(?=[:/]|$)", r"\g<1>127.0.0.1", url.strip().rstrip("/"), flags=re.IGNORECASE)
