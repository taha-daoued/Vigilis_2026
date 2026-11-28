# Modèle Firestore (projet `vigilis-2026`)

Trois collections : `users`, `alerts`, `alert_logs`. Les champs reprennent exactement les types du frontend (`web/src/services/types.ts`) pour que le passage du mock à FastAPI ne change pas les écrans.

**Principe de sécurité** : le client (navigateur) ne fait aucune écriture directe. Toute écriture passe par FastAPI (`firebase-admin`), qui vérifie l'ID token Firebase. Le client peut seulement lire, selon son rôle.

## `users/{uid}`
| Champ | Type | Remarque |
|---|---|---|
| `name` | string | |
| `email` | string | |
| `role` | `'user'` \| `'admin'` | Copie d'affichage. La **source de vérité** est le *custom claim* `role` du jeton. |
| `gpsConsent` | bool \| null | Null tant que l'utilisateur n'a pas répondu |
| `shareCamerasOnMap` | bool | |
| `createdAt` | timestamp | |

## `alerts/{alertId}` (un document par incident)
| Champ | Type | Remarque |
|---|---|---|
| `type` | `'violence'` \| `'chute'` \| `'sos'` \| `'vol'` \| `'incendie'` | `vol` est expérimental ; `incendie` ajouté le 23/11/2026 (feu ou fumée, pas d'indicateur expérimental) |
| `status` | `'nouveau'` \| `'en_cours'` \| `'cloture'` | |
| `score` | number 0-1 | Absent pour un SOS (pas d'IA) |
| `createdAt` | timestamp | Moment de l'événement |
| `receivedAt` | timestamp | Réception par le système (compteur d'attente) |
| `takenAt`, `closedAt` | timestamp | Optionnels |
| `resolution` | `'confirme'` \| `'fausse_alerte'` | Obligatoire à la clôture |
| `position` | `{lat, lng}` \| null | Null si GPS révoqué (« sans position ») |
| `source` | `'camera'` \| `'app'` | |
| `cameraId`, `userId` | string | Optionnels. `userId` = uid de l'émetteur d'un SOS |
| `description` | string | |
| `windowsConfirmed` | number | Fenêtres consécutives au-dessus du seuil (maximum sur l'événement si regroupé) |
| `eventId`, `detectionsCount`, `durationS`, `lastDetectedAt` | string, number, number, timestamp | Optionnels, présents si le service IA envoie un `eventId` : événement regroupé en un seul incident (voir « Contrat `POST /incidents` ») |
| `assignedTo` | string | uid de l'admin |
| `experimental` | bool | Vrai pour le vol |
| `imageUrl` | string | Pas de Storage (plan Spark) : à trancher (miniature réduite ou aucune image) |

## `alert_logs/{logId}` (journal d'audit, en ajout seulement)
| Champ | Type | Remarque |
|---|---|---|
| `incidentId` | string \| null | Null pour les événements système |
| `kind` | `detection`, `sos`, `prise_en_charge`, `cloture`, `resolution`, `reouverture`, `panne_camera`, `retablissement`, `reinitialisation` | |
| `action` | string | |
| `actor` | string | uid ou nom du service |
| `at` | timestamp | |

## Droits de lecture (règles Firestore, à écrire et tester)
| Collection | Utilisateur | Admin |
|---|---|---|
| `users/{uid}` | son propre document | tous |
| `alerts` | seulement ceux où `userId == uid` | tous |
| `alert_logs` | aucun accès | tous |
| Écriture (toutes) | **refusée** | **refusée** (FastAPI écrit avec `firebase-admin`) |

## Vie privée
- Ne pas écrire de position ni d'image dans les logs applicatifs.
- Durée de conservation à définir (le frontend affiche une valeur indicative).

## Tester les règles
```bash
cd web
npm run test:rules     # démarre l'émulateur Firestore, lance 14 tests, l'arrête
```
- Prérequis : Java (testé avec 23) et `firebase-tools`. Au premier lancement, l'émulateur (`.jar`, ~136 Mo) est téléchargé dans `~/.cache/firebase/emulators`.
- Port de l'émulateur : **8085** (8080 est pris par Apache sur le PC de développement).
- **Windows** : si Java échoue avec « Unable to establish loopback connection », définir un dossier temporaire court avant la commande (`TEMP=C:\tmpjava`, `TMP=C:\tmpjava`, `JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=C:\tmpjava`).
- Contrôle effectué : avec une règle volontairement trop permissive sur `alerts`, 6 tests sur 14 échouent ; les règles ont ensuite été restaurées.

## Contrat `POST /sos`
- **Authentification** : `Authorization: Bearer <ID token Firebase>` (tout utilisateur connecté).
- **Corps** : `{ "position": {"lat": number, "lng": number} | null, "positionSource": string (≤ 40 car., défaut "GPS") }`. Corps vide accepté (= « sans position »). Tout autre champ est refusé (422) : le client ne choisit ni `userId`, ni `status`, ni les dates.
- **Validation** : lat entre -90 et 90, lng entre -180 et 180.
- **Serveur** : écrit l'alerte (`type: sos`, `status: nouveau`, `source: app`, `userId` du jeton, heures serveur UTC, sans `score`) et une ligne `alert_logs` (`kind: sos`) dans la même écriture groupée.
- **Double appui** : si le même utilisateur a déjà un SOS `nouveau` depuis moins de 60 s, la réponse est `200 {"duplicate": true}` avec le même `id` ; aucune alerte supplémentaire.
- **Réponses** : `201 {"id", "status": "nouveau", "duplicate": false}`, `401` (jeton), `422` (corps invalide).

## Contrat `POST /incidents` (service IA uniquement)
- **Authentification** : en-tête `X-API-Key` (valeur de `AI_API_KEY` dans `backend/.env`). Un jeton Firebase, même admin, **ne suffit pas** (401). Si la clé n'est pas configurée, la route répond 503.
- **Corps** : `{ "type": "violence"|"chute"|"vol"|"incendie", "score": 0-1, "position": {lat,lng} (position de la caméra), "cameraId": "cam-1" (lettres, chiffres, _ . -, ≤ 64), "description": string (1-300), "windowsConfirmed": entier 1-1000, "detectedAt": ISO 8601 (facultatif) }`. Tout autre champ est refusé (422). Le type `sos` est refusé : il passe par `POST /sos`.
- **Serveur** : `source: camera`, `status: nouveau`, `receivedAt` = heure du serveur. `createdAt` = `detectedAt` s'il est plausible (pas dans le futur de plus de 5 s, pas plus vieux que 10 min), sinon l'heure du serveur. `vol` reçoit `experimental: true`. Une ligne `alert_logs` (`kind: detection`, `actor: service-ia`) est écrite avec l'alerte.
- **Doublons** : même `cameraId` et même `type` avec une alerte `nouveau` de moins de 30 s → `200 {"duplicate": true}` avec le même `id`.
- **Regroupement d'un événement qui dure (facultatif, rétrocompatible, 25/11/2026)** : le corps peut contenir `"eventId"` (lettres, chiffres, `_`, `-`, 8 à 64 caractères) et `"durationS"` (nombre de 0 à 86 400, durée de l'événement jusqu'ici). Une bagarre continue envoie la première détection (création, `201`) puis des mises à jour avec le **même** `eventId` (au plus une par minute côté service IA). Le backend retrouve l'incident **non clôturé** de même `cameraId`, même `type` et même `eventId` et le met à jour au lieu d'en créer un autre : `score` = maximum, `windowsConfirmed` = maximum, `durationS` = maximum, `detectionsCount` + 1, `lastDetectedAt` = heure du serveur, une ligne de journal « Détection répétée ». Le statut et l'assignation **ne changent jamais** : l'administrateur garde la main. Réponse : `200 {"id","status","duplicate":false,"updated":true}`. Un incident clôturé n'est pas rouvert : le même événement crée un nouvel incident. Si la première détection s'est perdue (backend coupé), la suivante crée l'incident. Sans `eventId`, le comportement est exactement l'ancien (doublon sous 30 s).
- **Réponses** : `201 {"id","status","duplicate":false}`, `200` (doublon ou mise à jour), `401`, `422`, `503`.
- Pas d'image : `imageUrl` reste un repère (`svg:<type>:0`) tant que le stockage n'est pas décidé.

## Champs d'un SOS suivi en direct (27/11/2026)
- `alerts.situation` : `braquage`, `enlevement` ou `suivi` (facultatif).
- `alerts.positionAt` : date de la dernière position reçue ; `alerts.position` contient cette position.
- `alerts.trail` : 120 points au plus `{lat, lng, at}` (`at` en texte ISO 8601).
- `alert_logs.kind` peut valoir `situation`.


## Champs d'un signalement témoin (27/11/2026)
- `alerts.source` vaut `temoin` ; `alerts.type` peut valoir `autre` ou `vol` (déclaré par le témoin).
- Témoignage après coup (`timing: "differe"` dans le corps) : `deferred: true`, `incidentDate` (AAAA-MM-JJ, obligatoire, non vérifiée), position toujours nulle, non urgent. `note` (facultative, 200 caractères) : précision lue par l'admin, jamais dans la notification.
- `declaredType`, `trainingConsent`, `hasVideo`, `videoMime`, `videoSize`, `videoExpiresAt`, `lastViewedAt`.
- Décision de l'admin : `verdict` (`confirme`, `corrige`, `fausse_alerte`), `reviewedBy`, `reviewedAt`.
- `alert_logs.kind` : `signalement`, `video_consultee`, `verification`, `consentement`. La vidéo elle-même n'est pas dans Firestore.
- `alerts.analysis` : avis de l'IA `{status, results[{kind, level, score, detail}], videoS, tookS, at}` ; `alert_logs.kind` : `analyse_ia`.
