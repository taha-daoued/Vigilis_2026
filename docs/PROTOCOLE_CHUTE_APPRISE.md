# Protocole : classifieur de chute sur séquences de points (étape 6, déclaré le 25/11/2026 avant tout résultat)

## Question
Les règles actuelles (`ai/vigilis_ai/fall.py`) détectent **34 chutes sur 62 (1 fausse alerte sur 61)** sur les sujets 1-3 de GMDCSA24 (réglages choisis sur ces mêmes sujets : chiffre optimiste) et
**6 sur 17 (0 sur 20)** sur le sujet 4 (déjà mesuré deux fois). Un classifieur appris sur des séquences de points du corps détecte-t-il plus de chutes à fausses alertes comparables ?

## Données et découpage
- Poses déjà calculées en cache (`ai/data/gmdcsa24_eval/dev/pose_cache`, 123 vidéos, sujets 1-3 ; `final/pose_cache`, sujet 4, 37 vidéos). Points du corps seulement, jamais d'images. Licence MIT de GMDCSA24.
- **Validation par sujet** : « leave-one-subject-out » sur les sujets 1, 2, 3 (on entraîne sur deux sujets, on évalue sur le troisième, trois fois). Rien d'un sujet évalué n'entre dans son entraînement.
- **Sujet 4** : non lu pour le classifieur pendant le développement. Voir « Règle de décision ». Il est **déjà lu deux fois pour les règles** et l'analyse de ses échecs a inspiré la correction du suivi du 18/11 : il n'est donc pas vierge, et sera présenté comme tel.

## Fenêtres et étiquettes
- Fenêtre de 3 s, pas de 0,5 s, sur la séquence de points d'une personne (la plus grande, par image). Caractéristiques calculées par fenêtre (une trentaine) : angle du tronc (début, fin, extrêmes), rapport largeur/hauteur du cadre des points (idem), hauteur du centre et sa variation (en hauteurs de personne), rapport de hauteur fin/début, vitesse verticale maximale, énergie de mouvement sur la dernière seconde, part des points visibles.
- Début de chute = durée de la vidéo - `after_fall_s` du fichier `labels.csv` (retrouvé aussi dans `Fall.csv`).
- Fenêtre **positive** : sa fin tombe entre 1 s et 3 s après le début de chute (elle contient la descente et le début de l'immobilité). Fenêtre **négative** : toute fenêtre d'une vidéo normale, ou d'une vidéo de chute dont la fin précède le début de chute. Les fenêtres de chute plus tardives sont ignorées à l'entraînement.
- Score vidéo = maximum dans le temps du plus petit des scores de deux fenêtres consécutives (une alerte exige deux fenêtres de suite, comme pour la violence).

## Candidats (liste fermée)
- **RF** : forêt aléatoire (200 arbres, profondeur 4, graine 2026, classes équilibrées). **LR** : régression logistique L2 (C = 1, variables centrées-réduites sur l'entraînement, classes équilibrées).
- Référence : les règles actuelles (inchangées, 34 sur 62 et 1 sur 61 en réglage).

## Critère et règle de décision
- Mesure : score vidéo hors-échantillon (leave-one-subject-out), 62 chutes et 61 normales. Intervalles à 95 % par bootstrap sur les vidéos (2000 tirages, graine 2026).
- Point de fonctionnement : le plus petit seuil donnant **au plus 1 fausse alerte sur 61** (même niveau que les règles), choisi sur les scores hors-échantillon cumulés (légèrement optimiste ; déclaré). AUC vidéo rapportée aussi.
- Choix entre RF et LR : plus grand nombre de chutes détectées à ce point de fonctionnement ; égalité : AUC.
- **Le classifieur est retenu seulement s'il détecte au moins 6 chutes de plus que les règles (>= 40 sur 62) à ce point de fonctionnement.** Sinon : résultat négatif écrit tel quel, le sujet 4 n'est pas lu.
- S'il est retenu : entraînement final sur les sujets 1-3, puis **UNE lecture du sujet 4** (3e lecture du sujet 4 au total, 1re pour le classifieur), au seuil figé, comparée aux règles sur les mêmes 37 vidéos, sans aucune modification après coup.

## Limites annoncées
- 160 vidéos courtes (5 à 13 s), 4 personnes, un logement : ne représente pas une caméra de surveillance. 62 chutes seulement : intervalles larges.
- L'immobilité exigée des règles est fixée à 2 s en évaluation (10 s en usage réel) ; le classifieur n'a pas de règle d'immobilité longue : à tester en direct avant tout branchement.
- Rien n'est branché dans le service IA.
