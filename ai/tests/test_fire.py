"""Règle de persistance du détecteur d'incendie : pics isolés, zones, rétrécissement, repos, seuils."""
from vigilis_ai.fire import Detection, FireDecision, FireParams, iou

ZONE = (0.40, 0.40, 0.60, 0.60)


def fire(conf=0.8, box=ZONE):
    return Detection("fire", conf, box)


def run(dec, frames, dt=1.0, start=0.0):
    """Envoie des images (liste de listes de détections) toutes les dt secondes ; renvoie la liste des alertes."""
    out = []
    for i, dets in enumerate(frames):
        ev = dec.update(dets, start + i * dt)
        if ev:
            out.append(ev)
    return out


def test_detection_isolee_ne_declenche_pas():
    dec = FireDecision(FireParams(min_hits=5))
    assert run(dec, [[fire()]] + [[]] * 9) == []


def test_detection_persistante_declenche_avec_score_moyen():
    dec = FireDecision(FireParams(min_hits=5, min_span_s=3))
    ev = run(dec, [[fire(0.6)], [fire(0.8)], [fire(0.7)], [fire(0.7)], [fire(0.7)]])
    assert len(ev) == 1 and ev[0].kind == "fire" and ev[0].hits == 5 and ev[0].score == 0.7


def test_confiance_sous_le_seuil_est_ignoree():
    dec = FireDecision(FireParams(fire_conf=0.5, min_hits=3, min_span_s=1))
    assert run(dec, [[fire(0.45)]] * 8) == []


def test_zones_differentes_ne_sadditionnent_pas():
    dec = FireDecision(FireParams(min_hits=4, min_span_s=2, window_s=10))
    gauche, droite = (0.0, 0.0, 0.2, 0.2), (0.7, 0.7, 0.9, 0.9)
    frames = [[fire(box=gauche)], [fire(box=droite)]] * 3
    assert run(dec, frames) == []


def test_zone_qui_retrecit_ne_declenche_pas():
    boites = [(0.3, 0.3, 0.7, 0.7), (0.32, 0.32, 0.68, 0.68), (0.35, 0.35, 0.65, 0.65),
              (0.4, 0.4, 0.6, 0.6), (0.42, 0.42, 0.58, 0.58), (0.45, 0.45, 0.55, 0.55)]
    frames = [[fire(box=b)] for b in boites]
    # toutes les boîtes sont bien dans la même zone (iou_min bas) : seul le rétrécissement doit refuser l'alerte
    assert run(FireDecision(FireParams(min_hits=6, min_span_s=3, shrink_min=0.6, iou_min=0.05)), frames) == []
    # témoin : même séquence, rétrécissement toléré -> alerte (prouve que le refus ci-dessus vient bien de la règle)
    assert len(run(FireDecision(FireParams(min_hits=6, min_span_s=3, shrink_min=0.1, iou_min=0.05)), frames)) == 1


def test_zone_qui_grandit_declenche():
    dec = FireDecision(FireParams(min_hits=6, min_span_s=3, iou_min=0.1))
    boites = [(0.45, 0.45, 0.55, 0.55), (0.43, 0.43, 0.57, 0.57), (0.41, 0.41, 0.59, 0.59),
              (0.4, 0.4, 0.6, 0.6), (0.38, 0.38, 0.62, 0.62), (0.35, 0.35, 0.65, 0.65)]
    assert len(run(dec, [[fire(box=b)] for b in boites])) == 1


def test_duree_minimale_exigee():
    dec = FireDecision(FireParams(min_hits=5, min_span_s=3))
    assert run(dec, [[fire()]] * 5, dt=0.2) == []     # 5 images en 0,8 s : trop court


def test_cooldown_puis_nouvelle_alerte():
    dec = FireDecision(FireParams(min_hits=3, min_span_s=1, cooldown_s=60, window_s=10))
    assert len(run(dec, [[fire()]] * 3)) == 1
    assert run(dec, [[fire()]] * 20, start=3) == []                 # encore dans le repos (jusqu'à t = 62)
    assert len(run(dec, [[fire()]] * 5, start=65)) == 1             # après le repos


def test_fumee_declenche_comme_feu_avec_son_propre_seuil():
    dec = FireDecision(FireParams(smoke_conf=0.5, min_hits=3, min_span_s=1))
    ev = run(dec, [[Detection("smoke", 0.6, ZONE)]] * 3)
    assert len(ev) == 1 and ev[0].kind == "smoke"


def test_classe_inconnue_ignoree():
    dec = FireDecision(FireParams(min_hits=2, min_span_s=1))
    assert run(dec, [[Detection("person", 0.99, ZONE)]] * 5) == []


def test_une_seule_detection_suffit_si_min_hits_vaut_1():
    """Régression : min_hits=1 provoquait une division par zéro dans le calcul du rétrécissement."""
    dec = FireDecision(FireParams(min_hits=1, min_span_s=0))
    ev = dec.update([fire(0.7)], 0.0)
    assert ev is not None and ev.hits == 1


def test_iou_cas_limites():
    assert iou(ZONE, ZONE) == 1.0
    assert iou((0, 0, 0.1, 0.1), (0.5, 0.5, 0.6, 0.6)) == 0.0
    assert iou((0, 0, 0, 0), (0, 0, 0, 0)) == 0.0


# --- FireMonitor ---

def test_moniteur_respecte_la_cadence_et_alerte_apres_persistance():
    from vigilis_ai.fire import FireMonitor
    appels = []

    def faux_modele(frame):
        appels.append(1)
        return [fire(0.9)]
    mon = FireMonitor(faux_modele, FireParams(min_hits=3, min_span_s=1), fps=1.0)
    events = []
    for i in range(50):                       # 5 s d'images à 10 images/s
        events += mon.push(None, i * 0.1)
    assert len(appels) == 5                   # une analyse par seconde seulement
    assert len(events) == 1 and events[0].kind == "fire"


def test_moniteur_survit_a_un_echec_du_modele():
    from vigilis_ai.fire import FireMonitor

    def casse(frame):
        raise RuntimeError("modèle indisponible")
    mon = FireMonitor(casse, fps=1.0)
    assert mon.push(None, 0.0) == [] and mon.last_dets == [] and mon.frames_done == 1
