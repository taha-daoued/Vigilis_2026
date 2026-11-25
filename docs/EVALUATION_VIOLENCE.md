# Évaluation de la détection de violence (VideoMAE sur RLVS)

> Résultats réels, mesurés **une seule fois** sur le jeu de test verrouillé. RLVS est un jeu facile : ces chiffres
> ne disent rien sur une scène de démonstration (voir les limites).

## Méthode
- **Modèle** : VideoMAE-base (Kinetics-400) affiné sur Kaggle, 3 époques, 16 images par clip (`ai/violence/train_videomae.py`).
- **Données** : RLVS, 2 000 vidéos après retrait des doublons, découpage figé 1 400 / 300 / 300 (graine 2026).
  Le jeu de test (300 vidéos : 150 violentes, 150 non violentes) n'a jamais servi à l'entraînement ni au choix du modèle.
- **Seuil** : 0,5, fixé avant la mesure.
- **Mesure** : `ai/violence/eval_violence_testset.py`, une fois (fichier-témoin `data/rlvs/test_done.json`).
  Un premier lancement a planté sur 13 fichiers `.avi` ignorés par le script, **avant tout résultat** ; filtre corrigé, puis relancé.

## Résultats (test, 300 vidéos)
| Mesure | Valeur |
|---|---|
| Violences détectées (rappel) | 149 sur 150 (0,993) |
| Fausses alertes | 4 sur 150 vidéos normales |
| Précision | 0,974 |
| F1 | 0,984 |
| Exactitude | 0,983 |
| Temps d'inférence d'un clip | 7,1 s sur CPU (16 images) |

Erreurs : 4 fausses alertes (`NV_20`, `NV_558`, `NV_571`, `NV_687`) et 1 violence manquée (`V_738`, probabilité 0,485).

## Baseline (jalon J11) : mouvement + classifieur simple
- **Méthode** (`ai/violence/baseline.py`) : flux optique (OpenCV) mesuré sur 8 paires d'images consécutives par vidéo,
  18 nombres (mouvement moyen, rapide, local sans le mouvement de caméra...), puis un classifieur classique. Trois
  classifieurs entraînés sur train, comparés sur val (régression logistique F1 0,72 ; forêt aléatoire 0,75 ; gradient
  boosting 0,76), le meilleur gardé, puis mesuré **une seule fois** sur le même test que VideoMAE (seuil 0,5).
- **Résultat sur le test** (gradient boosting) : 114 violences sur 150, 41 fausses alertes sur 150, précision 0,736,
  rappel 0,760, **F1 0,748**.

| Modèle (même test de 300 vidéos) | Rappel | Fausses alertes | F1 | Temps par clip (CPU) |
|---|---|---|---|---|
| Baseline mouvement + gradient boosting | 0,760 | 41 sur 150 | 0,748 | < 0,5 s (non chronométré précisément) |
| **VideoMAE affiné** | **0,993** | **4 sur 150** | **0,984** | 7,1 s |

VideoMAE apporte environ 24 points de F1 : le gain justifie son coût de calcul sur ce jeu. La baseline reste utile : elle
est quasi instantanée, mais elle confond fortement « beaucoup de mouvement » (sport, danse) avec violence.

## Essai en direct sur webcam (17/11/2026, un seul essai de 48 s)
Deux personnes dans un couloir : discussion, mains posées sur l'épaule, poussées légères et jeu de bras, **sans contact
violent**. Relevé fait sur l'enregistrement d'écran de la fenêtre (probabilité affichée toutes les 2 s) :
- probabilité de violence : **0,01 à 0,05** pendant 30 s, puis **0,26** de 34 s à la fin (lecture à l'écran ; **rejouée hors ligne le 22/11/2026, le maximum est 0,498**, juste sous le seuil) (fenêtre contenant les poussées) ;
- **jamais au-dessus du seuil de 0,5 : aucune alerte** envoyée (aucune nouvelle ligne dans Firestore) ;
- la valeur affichée ne change que toutes les 12 à 16 s environ (contre 7 s mesurées seules) : la pose et la violence se
  partagent le processeur.
Lecture prudente : **aucune fausse alerte** sur des gestes normaux et des poussées légères, mais cet essai ne prouve pas que
la violence jouée serait détectée (la scène n'était pas violente). Un seul essai, deux personnes, 3 à 4 fenêtres.

**Second essai (17/11/2026, 27 s) : bagarre jouée sans contact réel** (coups de poing mimés, bousculade, deux personnes,
couloir, vue de face à 2-3 m). Probabilité affichée : 0,00 jusqu'à 12 s, 0,16 de 14 à 22 s, 0,07 ensuite : **maximum 0,16,
jamais au-dessus de 0,5, aucune alerte : la bagarre jouée n'est pas détectée.** Contrôle : l'enregistrement de la scène
donné au modèle à pleine cadence (16 images sur 5 s, fenêtres glissantes) donne 0,02 à 0,23 : ce n'est donc **pas** un défaut
de cadence de la chaîne en direct (qui traite environ 2,5 à 3 images par seconde, comme les clips d'entraînement) mais une
limite du modèle sur ce type de scène (**écart de domaine** : RLVS = bagarres filmées dans la rue ou au téléphone, souvent à
plusieurs ; ici, une scène jouée en intérieur, mouvements mimés et retenus). Le seuil n'a **pas** été modifié pour
« faire passer » ces essais (cela reviendrait à régler sur deux vidéos de démonstration).

## Essai sur une vidéo de vidéosurveillance (18/11/2026, un montage d'actualités de 30 s)
Vidéo fournie par l'utilisateur (vol dans un café, Davis, Californie, 2018 ; montage de chaîne d'information avec bandeaux et
plans zoomés). **Elle n'est pas versionnée** (droits de la chaîne et de la police : à citer, pas à redistribuer). Analyse locale, rien envoyé.
Pas d'étiquette par seconde : lecture visuelle de l'auteur du test (voleur qui entre vers 4-8 s, bousculade près de la porte de 14 à 22 s).

| Fenêtre de 5 s (pas de 2,5 s) | 0-5 | 2,5-7,5 | 5-10 | 7,5-12,5 | 10-15 | 12,5-17,5 | 15-20 | 17,5-22,5 | 20-25 | 22,5-27,5 | 25-30 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Probabilité de violence | 0,04 | 0,66 | 0,92 | 0,93 | 0,52 | 0,37 | 0,94 | 0,99 | 0,99 | 0,96 | 0,84 |

- Calme au début (0,04), puis **très élevée pendant la bousculade (0,94 à 0,99)** : cohérent. Avec la règle du direct (2 fenêtres de suite au-dessus de 0,5),
  l'alerte partirait à la fin de la 2e fenêtre, vers 10 s de vidéo (+ environ 5,5 s de calcul), donc près du début de la bousculade.
- Mais elle est aussi élevée (0,92-0,93) quand le voleur entre en courant, **sans violence physique** : fausse alerte probable à cet endroit.
- Pose : le modèle ne voit que la cliente assise (tronc exploitable 61 %) ; aucune personne détectée sur les plans zoomés de la bousculade.
- Chute : aucune alerte avec les règles du direct (5 s) ; règles figées à 2 s : 1 alerte à 25,8 s (personne accroupie ou à terre derrière le comptoir,
  cadre large) : ambigu, ce n'est pas une chute accidentelle.
- Lecture : sur des images de vidéosurveillance ressemblant à RLVS, le modèle réagit bien ; c'est cohérent avec l'hypothèse de l'écart de domaine
  (échec sur la scène jouée en intérieur). Un seul extrait montés, **pas une mesure**.

## Amélioration hors RLVS : réentraînement sur RLVS + AIRTLab (22/11/2026)
Objectif : réduire les fausses alertes et l'écart de domaine hors RLVS. Détail du protocole : `docs/ENTRAINEMENT_VIOLENCE.md` et
`docs/DONNEES_VIOLENCE_ETAPE2.md`. **Aucun clip personnel** : données = RLVS (train) + AIRTLab (acteurs, négatifs difficiles :
câlins, saluts, sauts ; 350 clips, licence recherche et enseignement, Bianculli et al., Data in Brief, 2020), découpé par événement
(2 caméras ensemble) : train 230 / val 50 / test 70 clips. Entraînement sur Kaggle (GPU), 5 expériences : A (référence, modèle actuel),
B (RLVS + AIRTLab, miroir), C (+ négatifs difficiles x3), D (+ augmentations), E (+ gel et régularisation).

**Défaut de ma validation, à connaître** : la validation RLVS pendant l'entraînement prenait les 100 premières lignes d'un fichier trié,
**toutes non violentes** : le F1 RLVS affiché valait 0 et l'époque retenue a été choisie sur AIRTLab validation seul. Corrigé
(`balanced_subset`, testé) ; A à E ont été re-mesurés en local sur des validations équilibrées. Les journaux d'entraînement Kaggle ne sont pas à citer.

**Validation (seuil 0,5, aucun test lu)**
| Modèle | RLVS val (80) rappel / spéc. | AIRTLab val (50) rappel / spéc. | F1 AIRTLab | AUC AIRTLab |
|---|---|---|---|---|
| A (référence) | 1,00 / 1,00 | 0,87 / 0,35 | 0,754 | 0,768 |
| **B** | 1,00 / 0,975 | 0,93 / 0,70 | 0,875 | 0,917 |
| C | 1,00 / 1,00 | 0,80 / 0,70 | 0,800 | 0,852 |
| D | 1,00 / 1,00 | 0,77 / 0,65 | 0,767 | 0,817 |
| E | 1,00 / 1,00 | 0,73 / 0,65 | 0,746 | 0,832 |
B est le meilleur ; les augmentations (D) et le gel (E) n'apportent rien ici. 50 clips = 25 événements : écarts de 2-3 clips dans le bruit.

**Test, une seule mesure par modèle (seuil 0,5)**
| Jeu | Modèle | Rappel | Spécificité | Précision | F1 | AUC |
|---|---|---|---|---|---|---|
| RLVS test (300) | A | 0,993 (149/150) | 0,973 (4 FP) | 0,974 | 0,984 | n.c. |
| RLVS test (300) | B | 1,000 (150/150) | 0,973 (4 FP) | 0,974 | 0,987 | n.c. |
| AIRTLab test (70) | A | 0,86 (43/50) | 0,40 (12 FP/20) | 0,78 | 0,819 | 0,684 |
| AIRTLab test (70) | B | 0,98 (49/50) | 0,40 (12 FP/20) | 0,80 | 0,883 | 0,912 |
IC95 bootstrap par événement (AIRTLab test) : rappel A [0,73 ; 0,96], B [0,93 ; 1,00], différence B-A [+0,02 ; +0,25] ; AUC A [0,49 ; 0,87],
B [0,82 ; 0,98], différence [+0,08 ; +0,39] ; F1 A [0,69 ; 0,91], B [0,79 ; 0,96], différence [-0,02 ; +0,16] (non significative) ;
spécificité A [0,14 ; 0,70], B [0,13 ; 0,69], différence [-0,43 ; +0,36].
Pour mesurer B sur RLVS test, le témoin de verrouillage a été contourné (`--force`) : seconde lecture du test, mais d'un autre modèle, une fois chacun.
Résultats : `reports/data/airtlab_test_{A,B}.json`, `ai/data/rlvs/test_done_B.json`.

**Lecture honnête** : B détecte mieux la violence jouée (rappel et AUC en hausse, sans régression RLVS) mais **ne distingue pas mieux le normal** :
la spécificité reste à 0,40 sur le test (câlins 5/8, saluts 5/8, sauts 4/4, gestes de mains 2/4, tapes dans la main 2/2). La spécificité de 0,70
vue en validation ne s'est pas confirmée. Le défaut visé (mouvement rapproché pris pour de la violence) n'est donc **pas corrigé**.

**Seuil (validation uniquement, RLVS 80 + AIRTLab 50)** : pour B, 0,9 donne RLVS rappel 0,975 / spéc. 1,00 et AIRTLab rappel 0,87 / spéc. 0,85 ; 0,8 donne
1,00 / 1,00 et 0,87 / 0,80 ; 0,5 donne 1,00 / 0,975 et 0,93 / 0,70. Recommandation : 0,9 (compromis), choix bruité à 1-2 clips près.
Seuil **non appliqué** au test ni au modèle déployé. Règle 1/2/3 fenêtres et calibration : **non mesurées** (pas de flux continu étiqueté en validation).

**Limites** : 20 négatifs AIRTLab (10 événements) ; acteurs et scènes communs aux jeux AIRTLab (test non indépendant des personnes) ; 2 positions de caméra ;
pas de négatifs « entrée en courant » ; fausses alertes par heure non calculées ; les 3 vidéos de démonstration n'ont pas été rejouées avec B ;
le modèle déployé (`models/videomae_best.pt`) est inchangé (A).

## Calibration des probabilités (25/11/2026)
**Question** : les probabilités des modèles A et B sont-elles fiables (parmi les clips notés 0,8, environ 80 % sont-ils violents) ? Méthode : mise à l'échelle de
température (`ai/vigilis_ai/calibration.py`), un seul paramètre T, **ajusté sur la validation seulement** (RLVS val 80 clips + AIRTLab val 50 clips, mêmes clips
pour A et B). L'opération est strictement croissante : **le classement, donc l'AUC, ne change pas** (vérifié par assertion) ; seuls le sens des probabilités et le
choix du seuil changent. Aucune vidéo relue : le script lit les probabilités déjà enregistrées (`reports/data/*_scores.csv`, `ai/data/violence_test_resultats_*.csv`).

| Modèle | T (validation) | Validation poolée : ECE avant, après | RLVS val : ECE | AIRTLab val : ECE | AIRTLab test (contrôle) : ECE |
|---|---|---|---|---|---|
| A | 1,53 | 0,075, 0,072 | 0,025, **0,052** | 0,230, 0,201 | 0,149, 0,116 |
| B | 1,42 | 0,073, 0,068 | 0,018, **0,034** | 0,170, 0,145 | 0,131, 0,103 |

**Lecture honnête (résultat mitigé)** :
- Les deux modèles sont **bien calibrés sur RLVS** (ECE de 0,02 sur le test) et **trop sûrs d'eux sur AIRTLab** (ECE de 0,15 à 0,23). Un seul T (environ 1,5)
  adoucit les probabilités : cela aide sur AIRTLab (ECE en baisse, vérifié sur le contrôle de test) mais **dégrade RLVS** (ECE de 0,025 à 0,052), où le modèle
  n'avait pas besoin de correction. Sur la validation poolée, le gain est quasi nul (0,075 à 0,072).
- Le défaut observé est un écart de domaine, pas un défaut général de calibration : un T unique ne le corrige pas.
- Les courbes (`reports/figures/violence_calibration.png`) sont bruitées : 130 clips de validation, 2 à 15 clips par intervalle ; les probabilités enregistrées sont
  arrondies à 3 ou 4 décimales et écrêtées à 1e-4 avant le logit. Des écarts de quelques millièmes d'ECE ne sont pas significatifs.
- **Les probabilités de test (RLVS 300, AIRTLab 70) ont été relues dans leurs fichiers de résultats comme CONTRÔLE**, à la demande du responsable. Ce n'est pas une
  relecture des vidéos, et ni T ni aucun seuil n'a été choisi dessus.

**Effet sur le seuil (validation seulement, décisions identiques avant et après, vérifié par assertion)** : un seuil brut t correspond à un seuil calibré
sigmoïde(logit(t) / T). Pour B, le seuil brut 0,9 équivaut à **0,825** après calibration (A : 0,808) ; il donne, sur la validation, RLVS rappel 0,975 et spécificité 1,00,
AIRTLab rappel 0,87 et spécificité 0,85, ce qui **reproduit exactement** les valeurs déjà consignées plus haut. Le choix du seuil reste donc un compromis rappel / fausses
alertes de la validation, pas un effet de la calibration.

**Décision** : la calibration n'est **pas** branchée dans le détecteur : elle ne change aucune décision à seuil équivalent, et son effet net est nul sur la validation
poolée. Elle est conservée comme **diagnostic** (le modèle est trop sûr de lui hors domaine) et le module reste disponible pour afficher une probabilité plus honnête.
Commande : `cd ai ; python evaluation/calibrate_violence.py`. Sorties : `reports/data/calibration_violence.json`, `calibration_violence_bins.csv`.

## Brancher le modèle B avec le seuil 0,9 (25/11/2026)
**Ce qui est fait** : le modèle de violence se choisit par configuration, **A reste le défaut**. `VIGILIS_VIOLENCE_MODEL=B` dans `ai/.env` (ou `--violence-variant B` dans
`python -m vigilis_ai.view`) charge `ai/data/runs/B/best.pt` (hors git) avec le seuil 0,9 ; `--violence-model` et `--violence-threshold` remplacent poids et seuil. Un nom
inconnu, un seuil hors de ]0 ; 1[ ou des poids absents donnent une erreur explicite (`resolve_violence_model`, 13 tests dans `ai/tests/test_violence_model_choice.py`).
B ne remplace pas A : le choix reste à décider.

**Seuil (script `ai/evaluation/violence_threshold_b.py`, sortie `reports/data/violence_threshold_B.json`, aucune vidéo relue).** Le seuil 0,9 a été **déclaré à l'avance**
(recommandation de validation du 22/11/2026). Sur la validation (RLVS 80 + AIRTLab 50), critère = moyenne sur les deux sources de rappel + spécificité - 1 : le meilleur seuil
est **0,95** (0,854) et 0,9 donne 0,846, avec un plateau entre 0,85 et 0,95 : l'écart est dans le bruit, 0,9 est conservé.

**Mesure unique sur les sorties de test déjà enregistrées de B** (c'est la première application du seuil 0,9 à ces sorties ; B avait déjà été lu une fois à 0,5 ; aucun réglage
n'a suivi). Écarts appariés B à 0,9 moins A à 0,5, bootstrap par événement (2000 tirages) :

| Test | B à 0,9 : rappel, spécificité | A à 0,5 : rappel, spécificité | Écart apparié, rappel | Écart apparié, spécificité |
|---|---|---|---|---|
| AIRTLab (70 clips, 35 événements) | 0,880 [0,759 ; 0,979], 0,850 [0,70 ; 1,00] | 0,860, 0,400 [0,136 ; 0,70] | +0,020 [-0,087 ; +0,143] | **+0,450 [+0,214 ; +0,667]** |
| RLVS (300 clips) | 0,980 [0,953 ; 1,00], 0,993 [0,979 ; 1,00] | 0,993, 0,973 | -0,013 [-0,041 ; +0,013] | +0,020 [0,00 ; +0,046] |

**Lecture honnête** : sur AIRTLab, B à 0,9 réduit nettement les fausses alertes (spécificité de 0,40 à 0,85, intervalle exclu de zéro) sans perte de rappel significative ; sur RLVS,
pas de régression significative. Mais le test AIRTLab ne compte que **20 négatifs (10 événements)** : les intervalles sont larges, et la spécificité de 0,70 vue en validation sur
B à 0,5 ne s'était pas confirmée sur le test, ce qui invite à la prudence.

**Rejeu des 3 vidéos de démonstration, lecture seule, illustration qualitative (aucun seuil modifié, vidéos jamais utilisées pour régler)** : `ai/violence/replay_windows.py`,
sorties `reports/data/violence_demo_replay_{A,B}.csv` (probabilités seulement). Le rejeu de A reproduit les maxima du diagnostic du 17-18/11 (0,987, 0,203, 0,498 ; écart moyen
0,005 par fenêtre, maximum 0,117 sur une fenêtre, dû au découpage des images).

| Vidéo (fenêtres de 5 s, pas de 2,5 s) | A : maximum, fenêtres ≥ 0,5 | B : maximum, fenêtres ≥ 0,9 (≥ 0,5) |
|---|---|---|
| Discussion webcam, 48 s (18 fenêtres) | 0,498, 0 | 0,412, 0 (0) |
| Bagarre jouée sans contact, 27 s (10 fenêtres) | 0,203, 0 | **0,066**, 0 (0) |
| Vidéosurveillance de café, 30 s (11 fenêtres) | 0,987, 9 | 0,992, 7 (10) |

**Ce que cela montre** : B à 0,9 **ne corrige pas** l'écart de domaine sur la bagarre jouée (toujours aucune détection, probabilité maximale encore plus basse) ; sur le café, il
alerte toujours (7 fenêtres sur 11 à 0,9 ou plus) ; ce rejeu ne distingue pas la bousculade de la personne qui entre en courant (non étiquetées par fenêtre), il ne permet donc pas de dire si
la fausse alerte probable du 18/11 est réduite ; sur la discussion, il s'éloigne du seuil. Le gain de B mesuré
sur AIRTLab (spécificité) ne se voit donc pas sur ces trois vidéos, qui restent des illustrations sans valeur statistique. **Décision** : B n'est pas déployé par défaut ; il est
disponible par configuration.

## Limites
- RLVS est facile et très homogène (vidéos de rue, de téléphone, de caméra). Un F1 de 0,98 est proche de la validation : il
  n'y a pas de surapprentissage visible, mais cela ne prédit pas la performance dans une scène de salon ou de démonstration.
- Pas encore de mesure sur vidéos maison.
- 7,1 s par clip sur CPU : pas de temps réel ; analyse par fenêtres toutes les 7 à 10 s au mieux sur ce PC.
- Licences : VideoMAE affiné sur RLVS (CC-BY-NC-4.0) : usage académique non commercial.

## Reproduire
```bash
cd ai
venv\Scripts\python.exe violence\benchmark_speed.py models\videomae_best.pt
venv\Scripts\python.exe violence\eval_violence_testset.py models\videomae_best.pt data\rlvs\real-life-violence-situations-dataset.zip
```

## Export ONNX : parité et vitesse CPU (étape 4, 25/11/2026)
Mesure seulement : le service IA (`ai/`) reste sur PyTorch. Le pipeline ONNX est dans `ai_onnx/` (venv séparé, mêmes versions de torch, transformers, ultralytics et numpy, plus onnx 1.23, onnxruntime 1.32, onnxscript). Script : `ai_onnx/evaluation/export_onnx.py` ; brut : `reports/data/onnx_parity_latency.json`.

**Conditions** : CPU AMD (8 threads des deux côtés), 3 passes d'échauffement puis 20 (VideoMAE) ou 30 (YOLO) mesures, mêmes entrées, même session. Entrées : vidéos GMDCSA24 de réglage lues en local (aucune image écrite). **Seulement 11 fenêtres VideoMAE** (les vidéos sont courtes ; 20 prévues). Pour YOLO, la même image carrée 640x640 est donnée aux deux : un premier essai avec une image rectangulaire pour PyTorch donnait une fausse parité (écart de prétraitement, pas d'export) et n'est pas retenu.

| Modèle | Parité (écart maximal) | PyTorch médiane / p95 | ONNX médiane / p95 | Gain médian |
|---|---|---|---|---|
| VideoMAE A (350 Mo) | logits 2,9e-6 ; probabilité 3,6e-7 ; 0 changement de décision à 0,5 (11 fenêtres) | 3192 / 3369 ms | 3142 / 3283 ms | **1,6 %** (négligeable) |
| YOLO26n-pose | boîtes 0,0003 px ; confiance 1e-6 ; points clés 0,0004 px ; mêmes nombres de détections (50 images) | 170 / 194 ms | 108 / 123 ms | 37 % |
| YOLO26n incendie | boîtes 0,0002 px ; confiance 2e-6 ; mêmes nombres de détections (50 images) | 136 / 155 ms | 83 / 93 ms | 39 % |

**Lecture** : la parité est essentiellement exacte pour les trois modèles. L'ONNX accélère les deux YOLO (environ 37-39 %, prétraitement et post-traitement d'ultralytics inclus) mais **pas VideoMAE** (1,6 %, dans le bruit de mesure) : le goulot d'étranglement de la violence reste le calcul du transformeur. L'objectif d'alerte sous 3 s n'est donc pas atteint par l'export seul. Cette latence (3,2 s par fenêtre) est mesurée avec 8 threads dans cette session ; elle diffère des 7,1 s du diagnostic initial, mesurées dans d'autres conditions : ne pas les comparer entre elles.
Non mesuré : quantification int8, cadence sur le flux réel, B (même architecture que A, mêmes résultats attendus, non exporté). Rien n'est déployé.

## Fusion pose + vidéo (étape 5, 25/11/2026) : résultat négatif, test non lu
Protocole déclaré et commité **avant** tout résultat : `docs/PROTOCOLE_FUSION_POSE.md` (commit 017ee9d). Hypothèse : exiger deux personnes proches (YOLO26n-pose) en plus de la probabilité de B retire les fausses alertes d'une personne seule qui court. Règle : retenir un candidat seulement s'il dépasse B à 0,9 d'au moins 0,03 en validation, sinon ne pas lire le test.
Validation (RLVS val 80 + AIRTLab val 50, probabilités de B stockées, pose sur 16 images par clip). Script : `ai/evaluation/fusion_pose.py` ; brut : `reports/data/fusion_pose_features_val.csv`, `fusion_pose_decision.json`.

| Candidat | RLVS val : rappel / spéc. | AIRTLab val : rappel / spéc. | Critère (moy. rappel + spéc. - 1) |
|---|---|---|---|
| R1 : B à 0,9 (référence) | 0,975 / 1,00 | 0,867 / 0,85 | **0,846** (retrouve la valeur du 22/11) |
| G1 : B ≥ 0,9 et 2 personnes sur ≥ 25 % des images | 0,775 / 1,00 | 0,867 / 0,85 | 0,746 |
| G2 : idem sur ≥ 50 % des images | 0,650 / 1,00 | 0,867 / 0,85 | 0,683 |
| L : régression logistique [logit B, frac2, dmin], validation croisée par événement | 1,000 / 1,00 | 0,867 / 0,75 | 0,808 |

**Décision : aucun candidat n'atteint +0,03 (meilleur : L, -0,0375). Le test AIRTLab n'a pas été lu pour la fusion** ; le verrou est intact. La fusion n'est pas retenue.
**Lecture** : (1) les filtres G1 et G2 ne changent **aucune** fausse alerte d'AIRTLab (les négatifs difficiles y mettent déjà deux personnes), et font perdre 20 à 33 points de rappel sur RLVS, où la pose ne voit souvent pas deux personnes (angle, taille, occultation) ; l'hypothèse « une personne seule » ne tient donc pas sur ces données. (2) Le modèle appris L n'améliore pas la validation croisée (0,808 contre 0,846 : un peu plus de fausses alertes AIRTLab, rappel RLVS à 1,00). Avec 130 clips (25 événements AIRTLab) il n'y a de toute façon pas assez de données pour apprendre une fusion fiable.
**Limites** : caractéristiques de pose très simples (présence et distance, pas la vitesse ni les gestes) ; validation de petite taille ; la fusion n'a pas été essayée sur la scène du café ni sur la bagarre jouée. Rien n'est branché dans le service IA.
