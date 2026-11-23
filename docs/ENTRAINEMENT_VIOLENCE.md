# Violence : expériences d'entraînement A à E (exécutées le 22/11/2026)

> **Résultats : voir `docs/EVALUATION_VIOLENCE.md` (section « Amélioration hors RLVS »).** B retenu ; les journaux Kaggle ont une validation RLVS défectueuse (F1 = 0, sous-ensemble tout non violent), corrigée ensuite ; les sections ci-dessous décrivent le plan initial, y compris la voie « clips maison » abandonnée.

Script : `ai/violence/train_experiments.py` ; briques testées : `ai/violence/trainlib.py` (6 tests).
Départ de chaque expérience : le checkpoint actuel `models/videomae_best.pt`. Graine 2026, LR de base 2e-5, AdamW (décroissance
de poids 0,05), lot effectif 16 (2 x 8), 3 époques au plus, arrêt anticipé sur la validation (patience 2).

| Exp. | Contenu | Variable ajoutée par rapport à la précédente |
|---|---|---|
| **A** | Checkpoint actuel, aucun entraînement | référence |
| **B** | RLVS + clips maison (train), miroir seul | ajout des clips maison |
| **C** | B, négatifs difficiles tirés 3 fois plus | pondération des négatifs difficiles |
| **D** | C + recadrage/échelle (60-100 %), luminosité/contraste, flou ou JPEG, fenêtre temporelle de 40 à 100 % du clip | augmentations |
| **E** | D + 4 premières couches gelées, LR x0,9 par couche vers le bas, label smoothing 0,1 | gel et régularisation |

## Garde-fous codés
- `trainlib.select_rows` **refuse le jeu `test`** (RLVS ou maison) : levée d'erreur, testée.
- Les augmentations ne touchent que l'entraînement ; la validation lit toujours les mêmes images.
- Sélection du modèle sur la **validation uniquement** : moyenne des F1 par source (rlvs, home). Validation RLVS = sous-ensemble figé
  de 100 clips (CPU lent) ; le test RLVS verrouillé n'est pas touché.
- Part visée des clips maison dans les tirages : 50 % (`--home-share`), pour qu'ils ne soient pas noyés par RLVS.
- Config, versions, effectifs et métriques de validation écrits dans `runs/<exp>/` (`config.json`, `val_metrics.json`, `best.pt`).

## Coût mesuré sur ce PC (CPU, 3 pas d'entraînement, lot de 2)
**32,5 s par pas**, soit environ 16 s par clip. Projection arithmétique pour 240 tirages par époque : environ 65 min par époque,
**environ 3,3 h pour 3 époques**, plus la validation (environ 100 clips RLVS + clips maison, de l'ordre de 10 min par époque).
Ce chiffre est une **extrapolation** de 3 pas (sans pas d'optimiseur, démarrage compris), à confirmer au premier lancement. Quatre
expériences (B à E) représentent donc environ 15 h de calcul sur ce PC.

## Décision à prendre avant l'étape 3
Les clips maison ne doivent pas quitter le PC (consentement). Deux voies :
1. **Local (CPU)** : respecte le consentement, mais environ 15 h pour B à E ; réduire `--draws-per-epoch` ou lancer B puis D seulement.
2. **Kaggle (GPU)** : beaucoup plus rapide, mais envoie les clips à un service externe : **exige un consentement écrit mis à jour**
   (le modèle de `docs/TOURNAGE_VIOLENCE.md` dit le contraire).

## Commandes
```powershell
venv\Scripts\python.exe violence\train_experiments.py --exp B --measure
```
```powershell
venv\Scripts\python.exe violence\train_experiments.py --exp D --out runs\D
```

## Mise à jour du 22/11/2026 : exécution sur Kaggle avec AIRTLab (pas de clips maison)
Les données d'entraînement sont **RLVS + AIRTLab** (voir `docs/DONNEES_VIOLENCE_ETAPE2.md` §7). Aucun clip personnel n'est envoyé :
AIRTLab est cloné depuis GitHub dans le notebook. `package_kaggle.py` (clips maison) n'est plus nécessaire.

**Fichiers prêts** : [kaggle_experiences.ipynb](../ai/violence/kaggle_experiences.ipynb) et le dossier local
`ai/data/kaggle_upload/vigilis-code-modele/` (code, `split.csv`, `airtlab_split.csv`, `videomae_best.pt` de 345 Mo ; ignoré par git).

**À faire par vous (je ne téléverse rien)** :
1. kaggle.com > Datasets > New Dataset > glisser le dossier `vigilis-code-modele` > visibilité **Private**.
2. New Notebook > importer `kaggle_experiences.ipynb` > Add Input : le jeu *Real Life Violence Situations* et `vigilis-code-modele` ;
   réglages : GPU activé, Internet activé.
3. Exécuter les cellules dans l'ordre. La cellule « mesurer » donne la durée d'un pas : décider d'après elle des expériences à lancer
   (B, C, D, E ou seulement D). Une cellule par expérience.
4. Télécharger `vigilis_<exp>.zip` (onglet Output) dans `ai/runs/<exp>/`, puis, **en local, une seule fois par modèle**, la mesure du test
   (étape 5) : `venv\Scripts\python.exe violence\eval_airtlab.py runs\<exp>\best.pt --tag <exp> --split test`.
5. Supprimer ensuite le jeu privé et le notebook sur Kaggle si vous ne les gardez pas.

**Vérifié en local (CPU)** : un entraînement minimal de l'expérience D (4 tirages, 1 époque) tourne de bout en bout : lecture AIRTLab,
augmentations, validation par source, écriture de `config.json`, `val_metrics.json` et `best.pt`. Ses chiffres (2 pas seulement) ne
sont **pas** un résultat d'expérience. **Non vérifié** : l'exécution sur Kaggle même (chemins `/kaggle/input`, vitesse GPU, mémoire).
