# Détection d'incendie (module en cours, 22/11/2026)

> Rien n'est encore entraîné ni mesuré. Ce document fixe les données, le découpage et la règle ; il sera complété au fil des mesures.

## Données : D-Fire
- Source : dépôt officiel de Gaia (https://github.com/gaiasd/DFireDataset), archive `D-Fire.zip` (2,83 Gio, téléchargée le 22/11/2026,
  archive vérifiée : 43 060 fichiers, aucun corrompu). Dans `ai/data/dfire/` (ignoré par Git).
- **Licence** : le fichier LICENSE du dépôt est **CC0 1.0** ; d'autres pages indiquent CC BY 4.0 (miroir Roboflow) ou domaine public :
  on s'en tient au dépôt officiel et on **cite** : de Venâncio, Lisboa, Barbosa, *An automatic fire detection system based on deep
  convolutional neural networks for low-power, resource-constrained devices*, Neural Computing and Applications, 2022.
- Classes (vérifiées visuellement) : **0 = fumée, 1 = feu**. Boîtes au format YOLO. Du bruit d'annotation est probable (une boîte « feu » sur du ciel vue).
- Sources des images : `AoF` (caméras de surveillance), `WEB`, `PublicDataset`. Les images sont des images consécutives de vidéos.

## Découpage (`ai/fire/make_split.py`, graine 2026)
Le jeu `test` officiel est **verrouillé** (une seule lecture par modèle). La validation est prise dans `train` par **blocs de 100 images consécutives** d'une
même source (pas image par image : deux images voisines sont presque identiques).

| Jeu | Images | Sans feu ni fumée | Boîtes feu | Boîtes fumée |
|---|---|---|---|---|
| train | 14 621 | 6 631 | 9 159 | 8 385 |
| val | 2 600 | 1 202 | 2 655 | 1 165 |
| test (verrouillé) | 4 306 | 2 005 | 2 878 | 2 315 |

Limite connue : le test officiel et l'entraînement partagent les mêmes sources (mêmes caméras, mêmes types de scènes) : les chiffres ne prédisent pas une autre scène.

## Règle temporelle (`ai/vigilis_ai/fire.py`, 11 tests)
Alerte si, dans une même zone, au moins `min_hits` détections sur `window_s` secondes, étalées sur `min_span_s`, et la zone ne rétrécit pas (`shrink_min`) ; repos de 60 s.
Valeurs par défaut non validées, à régler sur la **validation** uniquement.

## Intégration (23/11/2026)
Type d'alerte `incendie` branché : backend (`DetectionRequest`, 3 tests), interface (type, libellé, couleur orange, pentagone, vignette, scénario de démonstration, 1 test),
client IA (`build_fire_body`, option `--fire --send` de `view.py`, 1 test). **Vérifié une fois en direct (23/11/2026 19:48, enregistrement d'écran de 66 s, observation et non mesure)** : flamme de briquet devant la webcam, bannière « INCENDIE DETECTE » vers 21 s, alerte envoyée au backend puis écrite dans Firestore, marqueur d'incendie (pentagone) sur la carte du dashboard connecté vers 29 s, détail de l'incident, clôture par l'administrateur avec la résolution « Confirmé ». Un seul essai, une flamme de gros plan ; délai de l'ordre de 20 à 30 s ; l'alerte d'essai est dans le vrai Firestore (données d'essai).
Priorité d'affichage de l'incendie par rapport au SOS et à la chute : **non décidée** (la file trie le SOS, puis le score, puis l'ancienneté).
Essai webcam du 23/11/2026 (briquet devant la caméra, observation sans mesure) : boîtes « feu » de confiance 0,36 à 0,76, bannière après environ 25 s ; aucun seuil modifié à cause de ce clip.

## Prochaines étapes
1. Référence simple (règle de couleur HSV) mesurée sur la validation.
2. Détecteur YOLO affiné (2 classes) ; entraînement hors de ce PC (processeur seul).
3. Choix du seuil de confiance et des paramètres de persistance sur la validation, puis **une** lecture du test.
4. Fausses alertes par heure sur des vidéos sans feu ; latence sur processeur.
5. Intégration : type d'alerte `incendie` (backend, Firestore, interface).

## Mise à jour du 22/11/2026 : entraînement sur Kaggle (préparé, pas encore lancé)
**Fichiers** : `ai/fire/kaggle_incendie.ipynb` (autonome : embarque le découpage et le script d'entraînement), `ai/fire/train_yolo.py`, `ai/fire/eval_dfire.py`,
`ai/fire/baseline_hsv.py`, `ai/fire/fire_metrics.py` (22 tests réussis avec `fire.py`).

**Référence mesurée sur la validation** (règle de couleur HSV, feu seulement, 2 600 images dont 1 180 avec feu) : **AUC 0,607**, presque le hasard ; le « meilleur » F1 (0,624)
vient d'un seuil qui déclare toutes les images positives (spécificité 0). La couleur seule ne distingue pas le feu (lampes, coucher de soleil, végétation sèche) :
c'est le point de comparaison à battre. Fichiers : `reports/data/dfire_baseline_hsv_val*.{json,csv}`.

**Essai local de la chaîne** (73 images, 1 époque, image 320 px, processeur) : l'entraînement, l'écriture des poids et `eval_dfire.py` fonctionnent de bout en bout.
Les chiffres de cet essai ne signifient rien. Les poids de départ `yolo26n.pt` (officiels Ultralytics, AGPL-3.0) sont téléchargés automatiquement.

**À faire par vous (je ne téléverse rien)**
1. kaggle.com > Datasets > New Dataset > téléverser `D-Fire.zip` (dans Téléchargements) > visibilité **Private** (CC0 : aucun souci de licence ; Kaggle décompresse l'archive).
2. New Notebook > importer `ai/fire/kaggle_incendie.ipynb` > Add Input : le jeu D-Fire ; réglages : GPU activé, Internet activé.
3. Exécuter dans l'ordre. La cellule « essai » donne la durée ; puis la cellule « entraînement » (yolo26n, 40 époques au plus).
4. Télécharger `vigilis_fire_yolo_n.zip` (onglet Output) et le placer dans `ai/runs/fire/`, puis en local :
   `venv\Scripts\python.exe fire\eval_dfire.py runs\fire\yolo_n\best.pt --tag n --split val --map` (validation d'abord ; le test une seule fois ensuite).

## Résultats du 23/11/2026 : yolo26n retenu, validation et vidéos sans feu
**Validation D-Fire (2 600 images, seuil 0,4, processeur)** : yolo26n feu ou fumée rappel 0,921, spécificité 0,984, F1 0,952, AUC 0,989 ; feu seul rappel 0,886 ; fumée seule rappel 0,744 ;
mAP50 0,743 ; 85 ms par image. yolo26s : F1 0,969, mAP50 0,754, mais 165 ms par image : **n retenu** (coût de calcul). Référence couleur HSV : AUC 0,607. Optimiste : époque choisie sur cette validation.
Fichiers : `reports/data/dfire_val_{n,s}.json`, `dfire_val_{n,s}_scores.csv`. Test officiel : **non lu**.

**Vidéos sans feu (dossier « FP » de D-Fire, 30 vidéos, 12,5 min, 1 image/s)** : scènes pièges (brouillard, nuages bas, phares, pluie, soleil). Aucune ne contient de feu : elles mesurent les
fausses alertes, pas la rapidité de détection. Elles servent au RÉGLAGE (non indépendantes). Détections par image à confiance 0,4 : 64 images sur 753.
- Règle par défaut (confiance 0,4, 5 détections sur 10 s) : **5 alertes sur 12,5 min**, presque toutes de la **fumée** sur brouillard ou nuages bas (FP19, FP34, FP35), une de feu (FP13).
- Réglage par classe (feu >= 0,5, fumée >= 0,7, 5 détections sur 10 s) : **0 alerte** sur ces vidéos. Coût : sur les images de validation, rappel du feu 0,795 et de la fumée 0,448 (contre 0,886 et 0,744 à 0,4).
- **Lecture prudente** : 0 alerte sur 0,21 h borne seulement le taux à environ 14 par heure (règle de trois) ; l'objectif de 1 par heure ne peut pas être démontré avec si peu de vidéo, et le réglage est choisi sur ces mêmes vidéos.
- La fumée est ambiguë par nature (brouillard, vapeur) : elle est le principal risque de fausses alertes.
- Aucune vidéo avec feu : le délai de détection et le rappel de la règle temporelle **ne sont pas mesurés**.

## Test officiel D-Fire, une seule lecture (23/11/2026, yolo26n, feu >= 0,5, fumée >= 0,7)
Seuils choisis sur la validation et les vidéos sans feu avant la lecture ; fichier-témoin `ai/data/dfire/test_done_n.json` ; résultats `reports/data/dfire_test_n.json` et `_scores.csv`.

| Cible (image par image, 4 306 images) | Rappel (IC95) | Spécificité (IC95) | Précision | F1 | AUC |
|---|---|---|---|---|---|
| Feu (seuil 0,5) | 0,733 (0,706 à 0,758) ; 817 sur 1 115 | 0,9994 (0,9977 à 0,9998) ; 2 fausses alertes | 0,998 | 0,845 | 0,986 |
| Fumée (seuil 0,7) | 0,448 (0,427 à 0,470) ; 933 sur 2 081 | 0,993 (0,989 à 0,996) ; 15 fausses alertes | 0,984 | 0,616 | 0,978 |
| Feu ou fumée | 0,619 ; 1 425 sur 2 301 | **1,000** ; 0 fausse alerte sur 2 005 | 1,000 | 0,765 | 0,990 |

mAP50 des boîtes 0,762 (mAP50-95 0,432) ; 98 ms par image sur processeur. Validation à titre de comparaison : mAP50 0,743.
**Lecture** : les seuils stricts donnent presque aucune fausse alerte mais **ratent 38 % des images avec feu ou fumée** (la fumée surtout : 55 % ratées). Ces chiffres sont **par image** :
la règle de persistance, qui regarde plusieurs images, peut rattraper des détections intermittentes, mais son rappel sur de vraies séquences avec feu **n'est pas mesuré** (aucune vidéo avec feu).
Limites : le test partage les sources (mêmes caméras) avec l'entraînement ; pas d'intervalle de confiance par scène ; AUC élevé (0,99) : le modèle classe bien, c'est le seuil strict qui coûte du rappel.
