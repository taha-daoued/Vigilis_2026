"""Choix du modèle de violence par configuration : A reste le défaut, B (seuil 0,9) seulement sur demande."""
import time

import numpy as np
import pytest

import vigilis_ai.violence as violence
from vigilis_ai.config import VIOLENCE_VARIANTS, ConfigError, load_config, violence_variant_from_env
from vigilis_ai.violence import (DEFAULT_VARIANT, VIOLENCE_MODELS, ViolenceDecision, ViolenceMonitor, ViolenceParams,
                                 resolve_violence_model)


@pytest.fixture
def fake_ai_dir(tmp_path, monkeypatch):
    """Faux dossier ai/ avec des poids factices aux emplacements du registre (les vrais poids ne sont pas dans git)."""
    for spec in VIOLENCE_MODELS.values():
        f = tmp_path / spec.weights
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"poids factices")
    monkeypatch.setattr(violence, "AI_DIR", tmp_path)
    return tmp_path


def test_a_is_the_default_with_threshold_0_5(fake_ai_dir):
    assert DEFAULT_VARIANT == "A"
    name, path, thr = resolve_violence_model()
    assert (name, thr) == ("A", 0.5)
    assert path == fake_ai_dir / "models" / "videomae_best.pt"


def test_b_uses_its_own_weights_and_the_threshold_chosen_on_validation(fake_ai_dir):
    name, path, thr = resolve_violence_model("B")
    assert (name, thr) == ("B", 0.9)
    assert path == fake_ai_dir / "data" / "runs" / "B" / "best.pt"
    assert resolve_violence_model("b")[0] == "B"  # insensible à la casse


def test_explicit_weights_and_threshold_override_the_variant(fake_ai_dir, tmp_path):
    custom = tmp_path / "autres.pt"
    custom.write_bytes(b"x")
    name, path, thr = resolve_violence_model("B", weights=str(custom), threshold=0.7)
    assert (name, path, thr) == ("B", custom, 0.7)


@pytest.mark.parametrize("bad", [0.0, 1.0, -0.1, 1.5])
def test_threshold_must_be_strictly_between_0_and_1(fake_ai_dir, bad):
    with pytest.raises(ValueError):
        resolve_violence_model("A", threshold=bad)


def test_unknown_variant_and_missing_weights_are_refused_with_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setattr(violence, "AI_DIR", tmp_path)  # dossier vide : aucun poids
    with pytest.raises(ValueError, match="inconnu"):
        resolve_violence_model("Z")
    with pytest.raises(FileNotFoundError, match="introuvables"):
        resolve_violence_model("B")


def test_config_variants_match_the_registry():
    assert set(VIOLENCE_VARIANTS) == set(VIOLENCE_MODELS)


def test_variant_from_environment_defaults_to_a_and_validates(tmp_path):
    absent = tmp_path / "absent.env"
    assert violence_variant_from_env(absent, environ={}) == "A"
    assert violence_variant_from_env(absent, environ={"VIGILIS_VIOLENCE_MODEL": "b"}) == "B"
    env = tmp_path / ".env"
    env.write_text("VIGILIS_VIOLENCE_MODEL=B\n", encoding="utf-8")
    assert violence_variant_from_env(env, environ={}) == "B"
    assert violence_variant_from_env(env, environ={"VIGILIS_VIOLENCE_MODEL": "A"}) == "A"  # l'environnement l'emporte
    with pytest.raises(ConfigError):
        violence_variant_from_env(absent, environ={"VIGILIS_VIOLENCE_MODEL": "C"})


def test_load_config_carries_the_variant_and_does_not_break_without_it(tmp_path):
    cfg = load_config(tmp_path / "absent.env", environ={"VIGILIS_API_KEY": "k"})
    assert cfg.violence_model == "A"
    cfg_b = load_config(tmp_path / "absent.env", environ={"VIGILIS_API_KEY": "k", "VIGILIS_VIOLENCE_MODEL": "B"})
    assert cfg_b.violence_model == "B"
    with pytest.raises(ConfigError):
        load_config(tmp_path / "absent.env", environ={"VIGILIS_API_KEY": "k", "VIGILIS_VIOLENCE_MODEL": "Z"})


def _alerts_for(threshold: float, prob: float, seconds: int = 12) -> int:
    """Nombre d'alertes d'un moniteur dont le modèle rend toujours `prob`, avec le seuil donné (images noires simulées)."""
    mon = ViolenceMonitor(lambda frames: prob, ViolenceParams(window_s=2.0, threshold=threshold, consecutive=2, cooldown_s=1000))
    events, t = [], 0.0
    frame = np.zeros((120, 160, 3), np.uint8)
    for _ in range(seconds * 10):
        t += 0.1
        mon.push(frame, t)
        events += mon.poll(t)
        time.sleep(0.002)
    mon.close()
    return len(events)


def test_same_scores_alert_with_a_threshold_but_not_with_b_threshold():
    """Une probabilité de 0,8 alerte avec le seuil de A (0,5) mais pas avec celui de B (0,9) : c'est l'effet voulu du seuil."""
    assert _alerts_for(VIOLENCE_MODELS["A"].threshold, 0.8) == 1
    assert _alerts_for(VIOLENCE_MODELS["B"].threshold, 0.8) == 0
    assert _alerts_for(VIOLENCE_MODELS["B"].threshold, 0.97) == 1  # une violence nette alerte avec les deux


def test_decision_threshold_is_inclusive_for_b():
    d = ViolenceDecision(ViolenceParams(threshold=0.9, consecutive=2, cooldown_s=60))
    assert d.update(0.9, 0) is None
    assert d.update(0.9, 3).windows_confirmed == 2  # 0,9 pile compte comme violence, comme pour A
