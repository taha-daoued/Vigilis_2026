# Protocole : fusion pose + vidéo pour la violence (étape 5, déclaré le 25/11/2026 avant tout résultat)

## Question et hypothèse
Le modèle vidéo (A ou B) se trompe surtout quand une personne seule bouge vite (entrée en courant dans le café : 0,92-0,93). Une violence suppose
au moins **deux personnes proches**. **Hypothèse H** : exiger une preuve de pose (deux personnes ou plus, proches) en plus de la probabilité vidéo réduit
les fausses alertes sans baisser le rappel. Cette fusion ne peut pas corriger une bagarre jouée non détectée par la vidéo (B : 0,066) : ce n'est pas son objectif.

## Données (aucun nouvel entraînement du modèle vidéo)
- Probabilités vidéo : sorties stockées de B sur la **validation** (`reports/data/airtlab_val_B_scores.csv` 50 clips / 25 événements, `rlvs_val_B_scores.csv` 80 clips).
- Pose : YOLO26n-pose (`ai/models/yolo26n-pose.pt`), 16 images régulièrement espacées par clip, en local, rien d'écrit sauf les nombres.
- **Test AIRTLab (70 clips, 35 événements)** : pose lue UNE fois, seulement si la règle de décision ci-dessous l'autorise. Test RLVS **non relu** (déclaré).

## Caractéristiques de pose (par clip)
- `frac2` : fraction des images avec au moins 2 personnes détectées (confiance de boîte ≥ 0,3).
- `dmin` : médiane, sur les images à 2 personnes ou plus, de la plus petite distance entre centres de torse, divisée par la hauteur moyenne des boîtes (0 : collées ; valeur grande si jamais 2 personnes).

## Candidats (liste complète et fermée)
- **R1** : B à 0,9 (référence, déclarée le 22/11).
- **R0** : A à 0,5 (référence).
- **G1** : B ≥ 0,9 ET `frac2` ≥ 0,25. **G2** : B ≥ 0,9 ET `frac2` ≥ 0,5. Aucun paramètre ajusté.
- **L** : régression logistique sur [logit(prob B), `frac2`, `dmin`] (3 variables, régularisation L2 fixe C = 1), ajustée sur la validation (130 clips), seuil 0,5 sur sa sortie.
  Estimée en validation croisée en 5 plis **par événement** (les deux caméras d'un événement restent ensemble).

## Critère et règle de décision (fixés maintenant)
- Critère de validation : moyenne sur les deux sources (RLVS val, AIRTLab val) de (rappel + spécificité - 1) ; pour L, valeur en validation croisée. Référence R1 = 0,846.
- On retient le meilleur candidat de fusion **seulement s'il dépasse R1 d'au moins 0,03 en validation**. Sinon : **résultat négatif écrit tel quel, le test n'est pas lu**.
- Si un candidat est retenu : UNE lecture du test AIRTLab (pose seule, probabilités B déjà stockées), rappel et spécificité avec IC95 par bootstrap par événement (2000 tirages, graine 2026)
  et écarts appariés par rapport à R1 et R0. Aucune modification après coup.

## Limites annoncées
- 130 clips de validation seulement (25 événements AIRTLab) : un gain de 0,03 est à peine distinguable du bruit. Le test AIRTLab n'a que 20 négatifs.
- Les acteurs d'AIRTLab sont communs aux trois découpages. RLVS est de la vidéo de rue souvent à plusieurs : peu de négatifs « une seule personne ».
- La pose sur 16 images ne mesure pas la vitesse des gestes.
