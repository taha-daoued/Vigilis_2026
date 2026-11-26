# Protocole : vérification sur le vrai Firestore (regroupement et copie mémoire)

Écrit le 26/11/2026, avant toute exécution. Aucun résultat n'est annoncé ici.

## Question
Le regroupement des détections (`eventId`) et la copie mémoire (`CachedRepository` + `on_snapshot`) ont été testés avec un dépôt en mémoire et une source simulée (`backend/tests/test_event_grouping.py`, `test_cache.py`). Se comportent-ils de la même façon avec le vrai client Firestore (projet `vigilis-2026`, plan Spark) ?

## Ce qui est déjà couvert, et ce qui ne l'est pas
- Couvert : la logique (fusion, score maximal, compteur, repli sans écoute) avec des doubles.
- Non couvert : `FirestoreRepository.find_open_event` (requête réelle, égalités seulement), `batch` alerte + journal, `FirestoreChangeSource` (état initial, délais, ordre des événements), cohérence entre écriture traversante et écoute, consommation de lectures.

## Étapes (dans l'ordre, arrêt à la première anomalie)
0. **Émulateur Firestore d'abord** (aucune donnée réelle, aucun quota) : mêmes scénarios que ci-dessous, via `FIRESTORE_EMULATOR_HOST`. Si l'émulateur n'est pas disponible sur ce PC, on le dit et on passe à l'étape 1 sans lui.
1. **Réel, écritures minimales** (environ 20 écritures, quelques centaines de lectures au plus) avec un `cameraId` réservé `cam-verif-<date>` (jamais utilisé par la démonstration) :
   - A. 3 `POST /incidents` avec le même `eventId` : attendu 1 seule alerte, `detectionsCount` = 3, score maximal, `durationS` maximal, 1 ligne de journal de création + 2 de détection répétée.
   - B. Même `eventId` après clôture de l'incident : attendu une nouvelle alerte (pas de fusion dans un incident clôturé).
   - C. Deux `eventId` différents, même caméra : attendu 2 alertes (hors fenêtre de déduplication de 30 s, donc l'essai attend 31 s ou passe par le chemin `eventId`).
   - D. Écriture faite par un autre processus directement dans Firestore : attendu que la copie la voie en moins de 5 s (écoute `on_snapshot`), sans relecture.
   - E. Écriture par le backend : la copie la voit tout de suite (écriture traversante), puis l'écoute ne crée pas de doublon.
   - F. Coupure de l'écoute (démarrage impossible) : attendu repli sur les lectures directes, puis nouvel essai après 60 s.
2. **Consommation** : relever le compteur de lectures du projet avant et après (console Firebase, lecture seule) ; attendu un ordre de grandeur de lectures égal au nombre de documents modifiés plus l'état initial (≤ 700), pas une lecture de 700 documents par interrogation du tableau de bord.
3. **Règles Firestore** : pas de changement ici ; elles restent testées par la suite existante.

## Critères (fixés avant)
- A à F : chaque attendu est vrai, sinon l'étape est notée « échec » avec le résultat réel.
- Étape 2 : si le quota est dépassé ou si les lectures par interrogation ne sont pas évitées, on le rapporte tel quel.
- Aucune donnée personnelle, aucun GPS réel (position fixe fictive), aucune image.

## Nettoyage
Tous les documents créés portent `cameraId = cam-verif-…` et sont listés dans un fichier de sortie. La suppression (ainsi que celle des anciennes alertes `cam-eval-*`) est une action destructive : elle n'est exécutée que sur autorisation explicite, document par document listé, ou par vous-même avec le script fourni.

## Limites déjà connues
- Un seul processus backend est testé ; pas de concurrence entre plusieurs instances.
- Le comportement exact du quota dépend du plan Spark et du compteur de la console, non lisible depuis le code.
- Un essai ne remplace pas la répétition générale de la démonstration (étape suivante du plan).
