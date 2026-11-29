# Essai d'un modèle de détection de vol (29/11/2026)

## Décision

**Modèle écarté, non intégré.** L'application n'a pas changé : le vol reste une déclaration de témoin, sans détection automatique. La détection de vol reste hors périmètre.

## Modèle essayé

- `OPear/videomae-large-finetuned-UCF-Crime` (Hugging Face), licence CC BY-NC 4.0 (usage non commercial).
- Utilisé tel quel, sans réentraînement. Poids lus sur le disque (`safetensors`), sans code distant ; aucun poids manquant ni inattendu.
- L'exactitude annoncée par l'auteur (92,96 %) n'a pas été vérifiée, et sa fiche ne dit pas clairement s'il s'agit de validation ou de test.

## Données

« Shoplifting Dataset (2022) », Mohd. Aquib Ansari et Dushyant Kumar Singh, MNNIT Allahabad, DOI [10.17632/r3yjf35hzr.1](https://doi.org/10.17632/r3yjf35hzr.1), licence CC BY 4.0.

- Scènes jouées en laboratoire ; le consentement des personnes filmées n'est pas mentionné.
- 182 vidéos (92 vols à l'étalage, 90 normales). Empreinte de l'archive conforme à celle publiée.
- Les vidéos restent sur le PC, hors de Git.

## Protocole, fixé avant l'essai

- Tirage de 30 vidéos par classe, graine 2026.
- Fenêtres de 5 s, pas de 2,5 s. Score d'une fenêtre : somme des probabilités `Burglary`, `Robbery`, `Shoplifting` et `Stealing`.
- Score d'une vidéo : sa fenêtre la plus forte. Seuil 0,5, jamais ajusté.
- Règle d'intégration : au moins 70 % des vols repérés (21/30) **et** au plus 20 % de fausses alertes (6/30).

## Résultats

| Vidéos | Au-dessus du seuil | Règle | Verdict |
|---|---|---|---|
| 30 vols | 30 | au moins 21 | atteint |
| 30 normales | 28 (fausses alertes) | au plus 6 | **non atteint** |

| Score par vidéo | Minimum | Médiane | Maximum |
|---|---|---|---|
| Vols | 0,764 | 0,928 | 0,996 |
| Normales | 0,035 | 0,932 | 0,980 |

- AUC = 0,500 : sur ces vidéos, le score ne distingue pas un vol d'une scène normale (niveau du hasard). Changer le seuil ne suffirait pas.
- Classe la plus probable, fenêtre par fenêtre : `Shoplifting` domine aussi bien sur les vidéos normales que sur les vols.
- Calcul sur le PC (CPU) : médiane d'environ 17 s par fenêtre de 5 s, 243 fenêtres, 69 minutes en tout. Trop lent pour le direct. Aucune erreur de lecture.

## Premier essai (14 vidéos locales), trompeur

Les 2 vidéos de vol dépassaient le seuil et aucune des 12 vidéos normales. Ce petit échantillon, aux scènes très différentes entre elles, ne permettait pas de conclure : l'essai sur 60 vidéos l'a contredit.

Hypothèse **non vérifiée** : le modèle réagirait au décor (type magasin) plus qu'au geste de voler.

## Limites

- Une seule base, jouée en laboratoire, 30 vidéos par classe.
- Le résultat porte sur ce modèle et ces vidéos, pas sur la détection de vol en général.

## Refaire l'essai

Il faut les poids dans `ai/models/theft_opear/` et les vidéos dans `ai/data/vol_mnnit/videos/Dataset/` (tous deux ignorés par Git). Depuis `ai/` :

```powershell
.\venv\Scripts\python.exe theft\run_mnnit.py
```

- Code : `ai/theft/scoring.py`, `trial.py`, `run_mnnit.py` ; tests des règles de score : `test_scoring.py`.
- Détail par vidéo : `ai/data/vol_mnnit/resultats.json` (hors de Git).
