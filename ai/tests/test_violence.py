"""Décision de violence (fenêtres consécutives, cooldown) et moniteur à fenêtre glissante, avec un faux modèle."""
import time

import numpy as np

from vigilis_ai.client import build_violence_body
from vigilis_ai.config import Config
from vigilis_ai.violence import N_FRAMES, ViolenceDecision, ViolenceMonitor, ViolenceParams


def test_un_pic_isole_ne_declenche_pas():
    d = ViolenceDecision(ViolenceParams(consecutive=2))
    assert d.update(0.95, 0) is None
    assert d.update(0.10, 5) is None          # la série est coupée
    assert d.update(0.95, 10) is None         # repart de zéro


def test_deux_fenetres_de_suite_declenchent_avec_le_score_moyen():
    d = ViolenceDecision(ViolenceParams(consecutive=2))
    assert d.update(0.8, 0) is None
    ev = d.update(0.6, 5)
    assert ev is not None and ev.score == 0.7 and ev.windows_confirmed == 2


def test_seuil_exact_compte_comme_violence():
    d = ViolenceDecision(ViolenceParams(threshold=0.5, consecutive=1))
    assert d.update(0.5, 0) is not None


def test_violence_qui_continue_est_le_meme_evenement_avec_une_mise_a_jour_par_minute():
    d = ViolenceDecision(ViolenceParams(consecutive=1, cooldown_s=60))
    first = d.update(0.9, 0)
    assert first is not None and first.update is False and first.event_id
    for t in (10, 20, 30, 40, 50):
        assert d.update(0.9, t) is None        # dans le délai : rien n'est renvoyé (une fenêtre toutes les 10 s)
    second = d.update(0.95, 61)                # après le délai : mise à jour du MÊME événement
    assert second is not None and second.update is True and second.event_id == first.event_id
    assert second.score == 0.95 and second.duration_s == 61.0


def test_scores_qui_oscillent_autour_du_seuil_ne_declenchent_jamais():
    d = ViolenceDecision(ViolenceParams(consecutive=2))
    for i, prob in enumerate([0.9, 0.3, 0.9, 0.3, 0.9, 0.3, 0.9, 0.3]):
        assert d.update(prob, 5 * i) is None


def test_une_bagarre_continue_ne_cree_qu_un_evenement_avec_des_mises_a_jour_a_score_maximal():
    ids = iter(["evt-aaaaaaaa", "evt-bbbbbbbb"])
    d = ViolenceDecision(ViolenceParams(consecutive=2, cooldown_s=60), new_id=lambda: next(ids))
    d.update(0.9, 0)
    created = d.update(0.8, 5)
    assert created is not None and created.event_id == "evt-aaaaaaaa" and created.windows_confirmed == 2 and created.score == 0.85
    emitted = [d.update(0.7 + (t % 3) / 10, t) for t in range(10, 190, 5)]   # 3 minutes de violence, une fenêtre toutes les 5 s
    updates = [e for e in emitted if e is not None]
    assert 2 <= len(updates) <= 3                                          # environ une mise à jour par minute, pas une par fenêtre
    assert {e.event_id for e in updates} == {"evt-aaaaaaaa"} and all(e.update for e in updates)
    assert max(e.score for e in updates) <= 0.9 and updates[-1].duration_s > 120


def test_deux_evenements_separes_ont_deux_identifiants():
    ids = iter(["evt-aaaaaaaa", "evt-bbbbbbbb"])
    d = ViolenceDecision(ViolenceParams(consecutive=2, cooldown_s=60, gap_s=30), new_id=lambda: next(ids))
    d.update(0.9, 0)
    first = d.update(0.9, 5)
    for t in (10, 20, 30, 40):                  # la scène se calme : fenêtres négatives
        assert d.update(0.05, t) is None
    assert d.update(0.9, 50) is None            # nouvelle violence : une seule fenêtre ne suffit pas, il faut de nouveau 2 de suite
    second = d.update(0.9, 55)
    assert first.event_id == "evt-aaaaaaaa" and second.event_id == "evt-bbbbbbbb" and second.update is False


def test_une_courte_accalmie_ne_coupe_pas_l_evenement():
    d = ViolenceDecision(ViolenceParams(consecutive=2, cooldown_s=10, gap_s=30))
    d.update(0.9, 0)
    first = d.update(0.9, 5)
    assert d.update(0.1, 10) is None            # une fenêtre calme (moins de gap_s sans violence) : même événement
    again = d.update(0.9, 20)
    assert again is not None and again.event_id == first.event_id and again.update is True


def test_apres_un_long_silence_une_seule_fenetre_positive_ne_declenche_pas():
    """Le défaut corrigé le 24/11 reste corrigé : aucune fenêtre ancienne ne s'accumule à travers un silence."""
    d = ViolenceDecision(ViolenceParams(consecutive=2, cooldown_s=60, gap_s=30))
    d.update(0.9, 0)
    assert d.update(0.9, 5) is not None
    assert d.update(0.95, 100) is None          # plus de 30 s sans violence : l'événement est fini, il faut 2 nouvelles fenêtres
    ev = d.update(0.95, 105)
    assert ev is not None and ev.windows_confirmed == 2 and ev.update is False


def _feed(mon, seconds, prob_holder, fps=10):
    """Envoie des images noires sur `seconds` secondes simulées ; renvoie les alertes."""
    events, t = [], 0.0
    frame = np.zeros((120, 160, 3), np.uint8)
    for _ in range(int(seconds * fps)):
        t += 1 / fps
        mon.push(frame, t)
        events += mon.poll(t)
        time.sleep(0.002)                      # laisse le fil du modèle travailler
    return events


def test_moniteur_envoie_16_images_et_alerte_apres_deux_fenetres():
    seen = []

    def fake(frames):
        seen.append(len(frames))
        assert frames[0].shape == (224, 224, 3)
        return 0.9

    mon = ViolenceMonitor(fake, ViolenceParams(window_s=2.0, consecutive=2, cooldown_s=1000))
    events = _feed(mon, 12, None)
    mon.close()
    assert seen and all(n == N_FRAMES for n in seen)
    assert len(events) == 1 and events[0].windows_confirmed == 2 and mon.last_prob == 0.9


def test_moniteur_une_violence_longue_donne_un_seul_evenement_et_ses_mises_a_jour():
    mon = ViolenceMonitor(lambda frames: 0.9, ViolenceParams(window_s=2.0, consecutive=2, cooldown_s=5))
    events = _feed(mon, 40, None)
    mon.close()
    assert len(events) >= 3
    assert events[0].update is False and all(e.update for e in events[1:])
    assert len({e.event_id for e in events}) == 1 and events[0].event_id
    assert events[-1].duration_s > events[0].duration_s


def test_moniteur_sans_violence_ne_declenche_rien():
    mon = ViolenceMonitor(lambda frames: 0.05, ViolenceParams(window_s=2.0))
    assert _feed(mon, 8, None) == []
    mon.close()
    assert mon.windows_done >= 1


def test_un_echec_du_modele_ne_plante_pas_la_camera():
    def boom(frames):
        raise RuntimeError("modèle indisponible")

    mon = ViolenceMonitor(boom, ViolenceParams(window_s=2.0))
    assert _feed(mon, 6, None) == []
    mon.close()


def test_corps_de_la_requete_respecte_le_contrat_backend():
    cfg = Config(api_url="http://x", api_key="k", camera_id="cam-1", camera_lat=6.5, camera_lng=3.4)
    from vigilis_ai.violence import ViolenceEvent
    body = build_violence_body(ViolenceEvent(0.83, 2), cfg)
    assert body["type"] == "violence" and body["score"] == 0.83 and body["windowsConfirmed"] == 2
    assert body["cameraId"] == "cam-1" and set(body) <= {"type", "score", "position", "cameraId", "description",
                                                           "windowsConfirmed", "detectedAt", "eventId", "durationS"}
    assert "eventId" not in body               # sans identifiant d'événement : corps identique à l'ancien contrat
    grouped = build_violence_body(ViolenceEvent(0.9, 3, "evt-0123456789ab", 125.4, True), cfg)
    assert grouped["eventId"] == "evt-0123456789ab" and grouped["durationS"] == 125.4 and grouped["windowsConfirmed"] == 3
    assert len(body["description"]) <= 300
