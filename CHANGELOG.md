# Changelog

## 26/11/2026 : WebSocket vers les administrateurs
- Backend : `app/realtime.py` (route `/ws`, concentrateur de connexions). Le jeton Firebase est envoyé dans le **premier message** (pas dans l'URL, qui serait écrite dans les journaux) ; rôle `admin` exigé, origine contrôlée, délai de 5 s, 50 connexions au plus. Le message est un simple signal `{"type":"changed"}` : aucune alerte, aucune position, aucun jeton. Signal envoyé après un SOS, une détection (création ou fusion) et un changement de statut. Dépendance ajoutée : `websockets`.
- Frontend : `services/http/realtime.ts` (reconnexion 1, 2, 4, 8 puis 10 s ; 30 s après un refus du serveur ; relecture complète à chaque reconnexion). Repli : interrogation toutes les 2,5 s sans WebSocket, toutes les 30 s avec. La santé affiche « temps réel actif » quand le WebSocket est ouvert. Utilisateurs simples inchangés.
- Tests : 17 backend (refus sans jeton, utilisateur, mauvaise origine, délai, signal par route, deux administrateurs, client mort, limite) et 12 frontend (faux WebSocket). Suites : 108 backend, 47 frontend. Un défaut du dépôt en mémoire des tests (`userId` absent d'une alerte de caméra) corrigé au passage.
- Mesure locale (`backend/scripts/measure_ws_delay.py`, vrai uvicorn, dépôt en mémoire, sans Firestore ni réseau) : de l'envoi du POST au signal reçu, médiane 9,3 ms et p95 13,3 ms pour 1 administrateur (200 essais), médiane 11,3 ms et p95 16,3 ms pour 10. Borne basse, pas la latence de démonstration.
- Essai réel dans le navigateur (backend et interface en mode connecté, session administrateur Firebase existante, vrai Firestore) : `/ws` accepté avec le vrai jeton ; la page Santé affiche « Connexion temps réel : Actif » ; avec le WebSocket ouvert, 1 appel à `/incidents` en 8 s au lieu de 3 environ ; une détection envoyée au backend (1 écriture réelle, caméra `cam-verif-ws`, alerte `9ClUHNeRKCnk7fAhxre8`) a provoqué la relecture du navigateur à la milliseconde où la réponse du POST est revenue, et la notification « Nouveau incident » s'est affichée (le POST a pris 2,3 s : écriture Firestore). Backend arrêté : interrogation toutes les 2,5 s (écarts 2488, 2507, 2501 ms) ; backend relancé : reconnexion automatique, retour à l'interrogation lente. Compte utilisateur simple (rôle `user`, connecté par l'utilisateur dans le panneau) : après rechargement, aucune nouvelle connexion `/ws` dans le journal du backend, interrogation toutes les 2,5 s (écarts 2509, 2492, 2501 ms), « Mes alertes » s'affiche ; aucun SOS envoyé. **Non testé** : plusieurs navigateurs en même temps, un jeton expiré en cours de connexion. Défaut déjà présent, non corrigé : backend arrêté, `refresh` (`stores/data.ts`) laisse une erreur non interceptée dans la console.

## 25/11/2026 : classifieur de chute sur séquences de points (étape 6) : non retenu
- Protocole déclaré avant les résultats (`docs/PROTOCOLE_CHUTE_APPRISE.md`), `ai/evaluation/fall_learned.py` (fenêtres de 3 s, RF et LR, validation par sujet, garde-fou sur la lecture du sujet 4).
- Sujets 1-3 hors sujet : RF 34/62 et LR 37/62 à 1 fausse alerte sur 61, contre 34/62 pour les règles ; il fallait +6. **Non retenu, sujet 4 non lu**, rien de branché. Détails dans `docs/EVALUATION_CHUTE.md`.

## 25/11/2026 : fusion pose + vidéo pour la violence (étape 5) : résultat négatif
- Protocole déclaré avant les résultats (`docs/PROTOCOLE_FUSION_POSE.md`), `ai/evaluation/fusion_pose.py` (caractéristiques de pose, candidats G1, G2, logistique L, règle de décision).
- Validation : aucun candidat n'atteint +0,03 sur B à 0,9 (meilleur : -0,0375). **Test AIRTLab non lu**, fusion non retenue, rien de branché. Détails dans `docs/EVALUATION_VIOLENCE.md`.

## 25/11/2026 : export ONNX, parité et vitesse (étape 4)
- Nouveau dossier `ai_onnx/` (venv séparé, `ai/` inchangé) et `ai_onnx/evaluation/export_onnx.py` : export de VideoMAE A, YOLO26n-pose et YOLO26n incendie, parité des sorties et latence CPU PyTorch contre ONNX Runtime. `*.onnx` hors git.
- Résultat : parité quasi exacte pour les trois. Gain de vitesse YOLO environ 37-39 % ; **VideoMAE 1,6 % (négligeable)**. Détails et limites (11 fenêtres, pas d'int8, rien de déployé) dans `docs/EVALUATION_VIOLENCE.md`.

## 25/11/2026 : regroupement des alertes de violence (étape 3)
- Contrat `POST /incidents` : champs **facultatifs** `eventId` et `durationS`. Même `eventId` sur la même caméra et le même type = un seul incident, mis à jour (score maximal, durée, nombre de détections). Statut et assignation jamais modifiés ; incident clôturé non rouvert ; sans `eventId`, comportement inchangé.
- Service IA : `ViolenceDecision` suit un événement (création après les fenêtres consécutives, puis une mise à jour par minute avec le même identifiant tant que la violence continue ; fin après 30 s sans fenêtre positive). Le correctif du 24/11 reste vrai : un nouvel événement exige de nouveau les fenêtres consécutives.
- 16 nouveaux tests backend (15 de regroupement : mise à jour, validation, coupure du backend, clôture ; 1 de copie mémoire) et 6 tests IA nouveaux ou réécrits (bagarre continue, deux événements séparés, accalmie courte, long silence, moniteur, corps du contrat). Deux anciens tests dépendaient de l'ancienne règle de délai de blocage et ont été remplacés. Suites : 91 backend, 185 IA.

## 25/11/2026 : modèle B sélectionnable, seuil 0,9 (étape 2)
- `VIGILIS_VIOLENCE_MODEL=A|B` (défaut A) ou `--violence-variant` : poids et seuil par variante (`resolve_violence_model`), erreurs explicites, 13 tests. A reste le défaut ; B n'est pas déployé.
- `ai/evaluation/violence_threshold_b.py` : seuil étudié sur la validation, puis une application du seuil 0,9 déclaré à l'avance aux sorties de test stockées, avec écarts appariés par bootstrap : AIRTLab spécificité +0,45 [+0,21 ; +0,67], rappel +0,02 (non significatif) ; RLVS sans régression significative.
- `ai/violence/replay_windows.py` : rejeu en lecture seule des 3 vidéos de démonstration (illustration). B ne corrige pas la bagarre jouée (probabilité maximale 0,066).

## 25/11/2026 : calibration des probabilités de violence (étape 1)
- Nouveau `ai/vigilis_ai/calibration.py` (mise à l'échelle de température, ECE, NLL, Brier, intervalles de fiabilité) et 8 tests.
- Nouveau `ai/evaluation/calibrate_violence.py` : T ajusté sur la validation (A : 1,53 ; B : 1,42), seuils brut et calibré comparés, figure `reports/figures/violence_calibration.png`.
- Résultat mitigé, écrit tel quel dans `docs/EVALUATION_VIOLENCE.md` : modèles bien calibrés sur RLVS, trop sûrs d'eux sur AIRTLab ; un seul T aide AIRTLab et dégrade RLVS ; aucune décision ne change à seuil équivalent. Calibration non branchée dans le détecteur.
- Le contrôle sur les probabilités de test déjà enregistrées est conservé, déclaré comme contrôle seulement.

## V1.1 : vues globales admin et utilisateur
Toujours 100 % mock : aucun backend, aucun Firebase, aucun appel réseau hors tuiles OSM.

### Admin
- **Centre de commande** (`/admin`) : `StatusBar`, `LiveMap`, `PriorityQueue`, `DayTimeline`.
- **File de priorité** : SOS, puis score, puis ancienneté ; compteur d'attente à la seconde (seuil réglable, ⚠ + texte) ; actions rapides.
- **Clôture avec résolution** obligatoire (Confirmé / Fausse alerte) via `<dialog>` natif, tracée dans l'audit.
- **Détail enrichi** : image + squelette simulé, score + fenêtres consécutives, mini-carte, incidents proches (± 10 min, ≤ 300 m), historique.
- **Santé** (`/admin/health`) : caméras, services (Simulé), latence vs objectif 3 s, panne caméra simulée / rétablir.
- **Statistiques** (`/admin/stats`) : carte de chaleur, répartition par type et caméra, délai de prise en charge, part de fausses alertes (calculée).
- **Mode supervision** : plein écran, texte agrandi, son (SOS et violence uniquement, muet par défaut).
- **Journal d'activité** : filtres admin / action / type / période, recherche, tri, export CSV.

### Utilisateur (PWA)
- Accueil : gros bouton SOS (appui long 1,5 s) + ligne d'état ; frise verticale de suivi en direct.
- Historique (« Mes alertes »), carte simple (caméras activables), centre de confidentialité (GPS révocable : le SOS part « sans position »), contacts de confiance (Prévu V2).

### Transversal
- Sélecteur de rôle sans déconnexion, visite guidée en 3 étapes, réinitialisation étendue (pannes, résolutions, préférences).
- Palette des types validée avec le validateur du skill `dataviz` : violence `#e11d48`, chute `#bf8a00` (les anciennes valeurs échouaient au plancher de vision normale).

### Données et services
- `Incident` : `receivedAt`, `takenAt`, `closedAt`, `resolution` ; `position` peut être `null` (SOS sans GPS).
- `Camera` : `lastFrameAt`, `incidentsToday`, `simulatedOutage` ; `SystemHealth`, `PrivacyPrefs`, `AlertLog.kind`.
- Nouvelles méthodes derrière `services/api.ts` (`getHealth`, `simulateCameraOutage`, `restoreCameras`, `PrefsApi`) ; clé de stockage `vigilis.demo.v2`.
- 34 tests (priorité, proximité, statistiques, CSV, services mock).

## V1 : démo statique
Voir le dépôt : dashboard admin, PWA utilisateur SOS, simulateur, couche services mock.
