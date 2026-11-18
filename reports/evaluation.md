# Évaluation des modèles d'IA de Vigilis

Mesures du 18/11/2026 sur le PC de développement : **AMD Ryzen 7 3750H (4 cœurs, 8 threads), 15,8 Go, sans GPU**, PyTorch 2.15
(CPU, 4 threads). Toutes les valeurs viennent des fichiers bruts de `reports/data/` ; les figures sont générées par
`ai/evaluation/make_figures.py`. Chaque ligne est étiquetée : **mesure**, **estimation** ou **observation** ; ce qui n'a pas
été exécuté est écrit « non exécuté » (voir `reports/test-matrix.csv`).

## 1. Synthèse et décisions

| Modèle | Rôle (classes) | Meilleure mesure | Limite principale | Décision |
|---|---|---|---|---|
| **YOLO26n-pose** + suivi | Personnes, 17 points du corps | Tronc exploitable 97 % (debout) et 93 % (couché) ; **175 ms par image** seule | Identifiant perdu **17,5 %** du temps quand la personne est couchée ; **764 ms** quand VideoMAE tourne | **GARDER** |
| **Règles de chute** (pas de réseau de neurones) | chute / activité normale | Direct : **6 chutes sur 8**, aucune fausse alerte observée | Jeu public : rappel **35 à 55 %** (cible proposée 80 %) ; délai **7,1 s** | **GARDER, présentée comme expérimentale** |
| **VideoMAE-base affiné** | violence / normal | Test RLVS : rappel **99,3 %**, spécificité **97,3 %**, F1 **0,984**, AUC **0,998** | **Bagarre jouée en intérieur non détectée** (max 0,16) ; **5,5 s** par fenêtre | **CONDITIONNEL** : décision finale après mesure sur clips maison |
| Baseline mouvement (flux optique + gradient boosting) | violence / normal | F1 0,748 | 41 fausses alertes sur 150 | **NON RETENUE** (référence du jalon J11) |
| VideoMAE en 8 bits (variante testée) | violence / normal | 4,5 s par fenêtre | Gain de 19 % seulement | **NON RETENU** |

Les cibles de la colonne « limite » sont **mes propositions** (le projet n'en fixe qu'une : moins de 3 s) ; elles sont à valider
avec l'encadrant.

**Les trois constats qui comptent**

1. **Le retard observé a plusieurs causes mesurées** (section 3). La plus nette, corrigée aujourd'hui : la webcam gardait
   environ 1 s d'images périmées ; l'âge de l'image traitée passe à 15 ms.
2. **Lancer la chute et la violence ensemble n'est pas viable sur ce PC** : la pose tombe à 1 image par seconde, ce qui
   dégrade les règles de chute. Décision à prendre (section 3.4).
3. **VideoMAE est excellent sur son jeu d'entraînement et non démontré sur votre scène** : il faut des clips maison pour décider.

## 2. Modèles qui tournent dans l'application, leur base et leur fonctionnement

```
webcam ─► lecture de la dernière image ─► YOLO26n-pose + suivi ─► règles de chute ───────────────┐
                (capture.py)               (pose.py)                (fall.py)                    ├─► POST /incidents
                      └─(images réduites 224x224, 5 s)─► VideoMAE (fil à part) ─► décision 2 fenêtres ┘     (client.py)
                                                       (violence.py)
```

| | YOLO26n-pose | Règles de chute | VideoMAE affiné | Baseline |
|---|---|---|---|---|
| **Nature** | Réseau de neurones de pose (Ultralytics) | Règles écrites à la main, sans apprentissage | Transformeur vidéo (ViT) | Flux optique OpenCV + HistGradientBoosting (scikit-learn) |
| **Base** | Modèle YOLO26n-pose pré-entraîné d'Ultralytics (points COCO), **non réentraîné** | Aucune | `MCG-NJU/videomae-base-finetuned-kinetics` (pré-entraîné sur Kinetics-400), **affiné par nous** sur RLVS | Aucune (entraînée par nous sur les mêmes 1 400 vidéos) |
| **Taille** | 3,7 M paramètres, 7,5 Mo | quelques dizaines de constantes | **86,2 M paramètres**, 329 Mo | 18 nombres par vidéo |
| **Entrée** | 1 image 640 px | 17 points + cadre de la personne, 5 s d'historique | **16 images** 224×224 réparties sur 5 s | 8 paires d'images consécutives |
| **Sortie** | personnes, points, identifiant de suivi (BoT-SORT d'Ultralytics) | alerte « chute », score 0,7 à 1,0 | probabilité de violence (0 à 1) | probabilité de violence |
| **Ce qui décide** | confiance minimale 0,3 | descente rapide du tronc ou du cadre, puis immobilité 5 s (10 s par défaut du code), angle du tronc | seuil 0,5, **2 fenêtres consécutives**, attente 60 s | seuil 0,5 |
| **Où** | CPU, 4 threads | CPU | CPU, fil séparé (fenêtre toutes les ~6 s) | hors application (référence seulement) |
| **Licence** | AGPL-3.0 | n/a | CC-BY-NC-4.0 (usage non commercial) | n/a |

Le suivi de secours (18/11) reconnaît une personne par la position de son cadre quand le suivi lui retire son identifiant.

## 3. Pourquoi la détection arrive avec du retard

![Latences](figures/latence_composants.png)

### 3.1 Budget de la chute (observé sur 7 alertes en direct)
| Étape | Valeur | Preuve |
|---|---|---|
| Immobilité exigée avant l'alerte | **5 s** (par conception) | réglage `--confirm-s 5` |
| Écart non décomposé (cadence des images, confirmation à l'image suivante, envoi) | environ **2 s** | médiane événement → réception **7,1 s** (7,08 à 7,41), `latency_live_alerts.json` |
| Envoi `POST /incidents` (clé, doublon, écriture Firestore) | médiane **0,30 s**, p95 0,52 s, max 1,2 s | mesure, 12 requêtes |
| Actualisation du tableau de bord | **0 à 2,5 s** (pas de WebSocket) | estimation de conception, non mesurée |

L'objectif **moins de 3 s n'est pas atteint pour la chute** : 5 s d'immobilité sont imposées pour éviter les fausses alertes. Après
la confirmation, la chaîne (pose + envoi + actualisation) est estimée à 0,5 à 3,0 s : à la limite.

### 3.2 Retard de la webcam (cause trouvée et corrigée)
Le pilote de la webcam (MSMF) gardait environ **32 images en attente (1,07 s)** quand le traitement est plus lent que la caméra.
La détection travaillait donc sur des images vieilles de plus d'une seconde. `LatestFrameReader` ne garde que la dernière image :
**âge médian 15 ms, max 48 ms**, 306 images périmées écartées (`latency_camera.json`, 5 tests automatiques). L'âge est mesuré
à partir de la lecture par notre code : la latence interne du pilote n'est pas observable.

### 3.3 Violence : lente par nature sur CPU
| Étape | Valeur |
|---|---|
| Remplissage de la fenêtre | ~4 s (80 % de 5 s) |
| Une fenêtre VideoMAE (16 images) | **5,5 s** médiane (p95 6,4 s) ; 5,8 s avec la pose en parallèle |
| 2 fenêtres consécutives avant l'alerte | **≈ 16 s au mieux (estimation)** |

Gains testés : 8 threads au lieu de 4 : aucun (5,4 s) ; 2 threads : 8,7 s ; poids 8 bits : 4,5 s (−19 %, précision non mesurée).
Non testés : export ONNX/OpenVINO, moins d'images (demande un réentraînement), GPU.

### 3.4 Pose + violence en même temps

| Cas | Pose médiane | Images par seconde |
|---|---|---|
| Pose seule | 175 ms (p95 308 ms) | 5,7 |
| Pose + VideoMAE en continu | **764 ms** (p95 1522 ms) | **1,03** |

À 1 image par seconde, une chute (fenêtre de descente 1,5 s) n'est vue que sur 1 ou 2 images : **les règles de chute sont
dégradées quand la violence tourne**. Options : (a) ne lancer que l'un des deux (recommandé aujourd'hui) ; (b) lancer VideoMAE
seulement quand la pose voit au moins 2 personnes ; (c) isoler VideoMAE dans un autre processus avec ses propres threads ; (d) un GPU.
Aucune n'est mise en œuvre.

## 4. Évaluation par modèle

### 4.1 Pose et suivi (YOLO26n-pose) : 160 vidéos GMDCSA24, une personne par vidéo
![Pose et suivi](figures/pose_suivi.png)

| Mesure | Résultat |
|---|---|
| Tronc exploitable, debout / couché | 97,2 % (5844) / 93,3 % (2937) |
| Détections **sans identifiant** debout / **couché** | 2,6 % / **17,5 %** |
| Vidéos avec changement d'identifiant | 10 sur 160 |
| Détections de personne en trop | 0,008 par image |
| Latence | 175 ms (voir 3.4) |

**Décision : garder.** Point faible : le suivi perd la personne quand elle se couche, ce qui avait empêché toute alerte lors de
l'essai du 18/11 matin ; le suivi de secours y répond. Je n'ai pas comparé d'autre modèle de pose (aucun téléchargement fait).
Les points ne sont pas évalués contre des points annotés (aucun jeu annoté disponible) : seule leur exploitabilité l'est.

### 4.2 Règles de chute : classes chute / activité normale
![Rappel](figures/chute_rappel.png)

| Jeu (règles figées, immobilité 2 s) | TP | FN | FP | TN | Rappel (IC95 %) | Précision | F1 | Délai médian |
|---|---|---|---|---|---|---|---|---|
| Réglage, sujets 1-3 (62 chutes, 61 normales) | 34 | 28 | 1 | 60 | 54,8 % (42,5-66,6) | 97,1 % | 0,70 | 2,1 s |
| Sujet 4 (17 chutes, 20 normales) | 6 | 11 | 0 | 20 | 35,3 % (17,3-58,7) | 100 % | 0,52 | 2,1 s |

- Les règles par défaut donnent 33/62 et 6/17 : les réglages figés n'apportent presque rien de plus.
- À 5 s d'immobilité (réglage du direct), le jeu donne 3/62 et 0/17 : **non concluant**, car les vidéos de 5 à 13 s ne montrent la
  personne au sol que 2 à 4 s. Le réglage du direct n'a donc de mesure qu'en direct.
- **Direct webcam** (lit, de face) : 6 chutes sur 8, aucune fausse alerte observée ; les 3 dernières vérifiées sur enregistrement.
- Fausses alertes par heure : 6,5 sur le jeu de réglage, mais ce chiffre vient de 0,15 h d'activités choisies : **non transposable**
  à une journée réelle (non mesuré).
- Le sujet 4 a été mesuré 3 fois : ses chiffres ne sont plus indépendants.

**Décision : garder, comme fonction expérimentale.** Le rappel est loin de la cible proposée (80 %), le délai de 7 s aussi. À mesurer :
chutes vers l'arrière ou de côté, corps partiellement caché, séries de négatifs difficiles (couché lent, assis vite).

### 4.3 VideoMAE affiné : classes violence / normal
![ROC et seuils](figures/violence_roc_seuils.png)

| Test RLVS verrouillé, seuil 0,5, mesuré une fois | VideoMAE | Baseline |
|---|---|---|
| Violences détectées (TP / FN) | 149 / 1 | 114 / 36 |
| Fausses alertes (FP) / vrais négatifs (TN) | 4 / 146 | 41 / 109 |
| Rappel (IC95 %) | **99,3 %** (97,8-100) | 76,0 % (68,8-82,5) |
| Spécificité (IC95 %) | **97,3 %** (94,4-99,4) | 72,7 % (65,4-79,6) |
| Précision | 97,4 % | 73,6 % |
| F1 (IC95 %) | **0,984** (0,967-0,997) | 0,748 (0,690-0,799) |
| AUC ROC / AUC précision-rappel | **0,998 / 0,998** | 0,789 / 0,761 |

- Le seuil 0,5 a été fixé avant la mesure ; la courbe de seuil sert à comprendre, pas à régler : 0,5 est près du meilleur compromis.
- **Direct (observation)** : sur un essai de bagarre jouée sans contact en intérieur, **aucune détection** (probabilité max 0,16 ; l'enregistrement
  donné au modèle à pleine cadence : 0,02 à 0,23) ; gestes normaux : aucune alerte (48 s). Un seul essai, deux personnes.
- Cause probable (non prouvée) : **écart de domaine** entre RLVS (bagarres filmées dans la rue ou au téléphone) et une scène d'intérieur jouée.
- Fausses alertes par heure : 19,4 par heure de clips RLVS (par clip, pas par fenêtre : non transposable).

**Décision : conditionnelle.** Garder le modèle, **ne pas le présenter comme validé pour la démonstration** tant que les clips maison
ne sont pas mesurés. Conditions proposées pour le garder : rappel ≥ 90 % et spécificité ≥ 95 % sur les clips maison de test. Sinon : l'annoncer
comme résultat de recherche sur RLVS avec son écart de domaine, ou passer à une approche par la pose.

### 4.4 Baseline et variante 8 bits
La baseline reste utile : elle prouve que VideoMAE apporte environ 24 points de F1 sur ce jeu (jalon J11). Elle n'est pas retenue en usage.
La variante 8 bits (4,5 s) n'est pas retenue : gain trop faible, précision non vérifiée.

## 5. Ce qui n'a pas été fait

| Point | État |
|---|---|
| Clips maison de violence et de chute (protocole prêt) | **non exécuté** |
| Charge avec une dizaine de clients simulés (Locust) | **non exécuté** |
| Répétition générale **sans Internet** : Firestore est en ligne, il faut prévoir l'émulateur | **non exécuté** |
| Latence de bout en bout jusqu'à l'affichage (WebSocket absent) | **non mesurée**, estimée |
| Panne caméra ou réseau réelle | tests unitaires seulement |
| Comparaison avec d'autres modèles de pose ou de violence | non faite |

## 6. Prochaines mesures recommandées (dans cet ordre)
1. Tourner les clips maison (violence jouée, gestes normaux difficiles) et mesurer VideoMAE **sans rien changer**.
2. Décider : lancer chute et violence ensemble ou séparément (3.4) ; le plus simple est un seul des deux selon le scénario de démonstration.
3. Mesurer les chutes manquées en direct (enregistrer l'écran à chaque session) et des négatifs difficiles par séries comptées.
4. Mesurer la latence jusqu'à l'affichage (horodatage dans le tableau de bord) et décomposer les 2 s restantes de la chaîne de chute.
5. Préparer la répétition sans Internet (émulateur Firestore) et la vidéo de démonstration de secours.

## 7. Reproduire
```bash
cd ai
venv\Scripts\python.exe evaluation\profile_models.py        # latences pose et VideoMAE
venv\Scripts\python.exe evaluation\profile_concurrent.py    # pose et VideoMAE en parallèle
venv\Scripts\python.exe evaluation\profile_camera.py        # retard de la webcam (webcam libre)
venv\Scripts\python.exe evaluation\profile_backend.py       # POST /incidents (crée 12 alertes de test) ...
cd ..\backend && set PYTHONPATH=. && venv\Scripts\python.exe ..\ai\evaluation\cleanup_eval_alerts.py   # ... puis les supprime
cd ..\ai
venv\Scripts\python.exe evaluation\metrics_fall.py          # chute (cache de pose)
venv\Scripts\python.exe evaluation\metrics_violence.py      # violence (probabilités du test)
venv\Scripts\python.exe evaluation\metrics_pose.py          # pose et suivi
venv\Scripts\python.exe evaluation\make_figures.py          # figures
```
Données : GMDCSA24 (MIT, 160 vidéos, 4 sujets), RLVS (2 000 vidéos après doublons, découpage figé 1 400 / 300 / 300, graine 2026),
poids `ai/models/videomae_best.pt` (329 Mo, non versionné), `yolo26n-pose.pt`. Version du code : voir le dernier commit du dépôt.
