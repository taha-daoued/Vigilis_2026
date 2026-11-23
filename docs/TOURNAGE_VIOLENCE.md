# Tournage des clips maison (guide pas à pas, minimum 60 clips)

Complète `docs/DONNEES_VIOLENCE_ETAPE2.md`. Hypothèse retenue : **3 groupes de personnes consentantes** (A, B, C).
Règle : **A tourne le train, B la validation, C le test.** Un groupe et un lieu ne servent qu'à un seul jeu.
Vous pouvez figurer dans chaque groupe **seulement** si la règle du test reste respectée : **aucune personne du test (C),
vous compris, ne doit apparaître dans train ou val.** Si vous voulez filmer, jouez dans A et B, pas dans C.

## Avant de commencer
1. **Consentement écrit** par personne, daté, modèle ci-dessous. Les noms restent hors du dépôt ; on utilise des codes (`A1`, `A2`, `B1`...).
2. Quitter `view` (touche q) : la webcam ne doit pas être utilisée. Caméra fixe, personnes entières dans l'image.
3. Violence **jouée sans contact**. Arrêter dès qu'une personne est mal à l'aise.

## Quotas minimum (60 clips : 30 violence, 30 normal)
| Jeu | Groupe | Lieu | Violence | Normal (au moins la moitié de négatifs difficiles) |
|---|---|---|---|---|
| train | A | L1 | 15 : coup_mime 4, bousculade 4, saisie_bras 3, poussee_retenue 2, bagarre_sol_mime 2 | 15 : course 3, sport 2, danse 2, jeu_bras 2, poussee_amicale 2, embrassade 1, chute 1, marche 1, discussion 1 |
| val | B | L2 | 5 : coup_mime 2, bousculade 1, saisie_bras 1, poussee_retenue 1 | 5 : course 1, jeu_bras 1, poussee_amicale 1, danse 1, discussion 1 |
| **test** | **C** | **L3** | 10 : coup_mime 3, bousculade 3, saisie_bras 2, poussee_retenue 1, bagarre_sol_mime 1 | 10 : course 2 (dont une **entrée en courant** dans le champ), sport 1, danse 1, jeu_bras 2, embrassade 1, poussee_amicale 1, chute 1, marche 1 |

Pour aller vers 100 clips, ajouter des **lieux, angles et distances** (pas seulement répéter) : angle `face`, `haut`
(caméra à plus de 2,2 m), `cote` ; distance `2`, `4`, `6` ; éclairage `jour`, `lampe`, `contrejour`.

## Commandes (depuis `D:\PFE_FEDI\Vigilis\ai`)
Chaque lot de clips écrit sa ligne dans `data\clips_maison\meta.csv` : pas de saisie à la main.
`--consentement-ok` ne se met que si **toutes** les personnes du clip ont signé.
```powershell
venv\Scripts\python.exe -m vigilis_ai.clips_maison --classe violence --split train --n 4 --categorie coup_mime --lieu L1 --personnes "A1;A2" --angle face --distance-m 3 --eclairage jour --consentement-ok
```
```powershell
venv\Scripts\python.exe -m vigilis_ai.clips_maison --classe normal --split train --n 3 --categorie course --lieu L1 --personnes "A1;A2" --angle face --distance-m 3 --eclairage jour --consentement-ok
```
Pour la validation et le test, changer `--split val` / `--split test` et utiliser les personnes et lieux de B / C.
Un lot par catégorie (la catégorie est écrite pour tous les clips du lot).

## Contrôle après tournage
```powershell
venv\Scripts\python.exe violence\manifest.py data\clips_maison
```
La commande doit afficher les effectifs par jeu, puis **aucune ERREUR**. Envoyez-moi sa sortie (sans noms de personnes).

## Verrou du test
Une fois les clips `test` tournés : **ne pas les regarder défiler dans un outil de mesure, ne pas les essayer**, ne pas
les utiliser pour régler quoi que ce soit. Ils ne sont lus qu'une fois pour le modèle de référence (A) et une fois
pour le meilleur modèle, à l'étape 5.

## Modèle de consentement (à imprimer ou copier, un par personne)
> Je, soussigné(e) (nom, hors dépôt), accepte d'être filmé(e) par (votre nom) pour son projet de fin d'études, afin
> de tester un système de détection de violence. Les scènes de violence sont jouées, sans contact. Les vidéos restent sur
> son ordinateur, ne sont ni publiées ni envoyées à un service externe, servent à entraîner et évaluer le modèle, et
> seront supprimées après la soutenance ou sur ma demande. Je suis majeur(e). Date et signature.
