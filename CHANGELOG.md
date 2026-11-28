# Changelog

## 28/11/2026 : témoignage après coup (non urgent)
- « Filmer maintenant » reste une alerte ; « Choisir une vidéo » devient un témoignage après coup : date de l'incident demandée, position actuelle refusée par le serveur, hors de la file des urgences, sans son ni délai d'attente.
- Notification aux admins avec la nature et la date déclarée ; la précision libre n'y figure pas.
- Type « Vol » ajouté au signalement témoin (déclaration seulement, aucune détection de vol).
- Limite : le bouton utilisé et la date sont des déclarations, rien ne prouve quand la vidéo a été filmée.
- Tests : backend et interface réussis ; parcours vérifié en démo à 375 × 812. **Non testé** : notification datée réelle et parcours sur iPhone.

## 28/11/2026 : aide au signalement vidéo
- Deux boutons « Filmer maintenant » et « Choisir une vidéo » ; quand la vidéo est trop longue ou trop lourde, explication pour la raccourcir sur le téléphone. Limites inchangées (15 s, 30 Mo).
- Vu en émulation 375 × 812. **Non testé** : le choix et le raccourcissement sur un vrai iPhone.

## 28/11/2026 : état réel du service IA
- Mode connecté : « Actif » si le service IA a contacté le serveur depuis moins de 2 minutes (champ « ai » de /health), au lieu de « Inactif » en permanence ; badges « Simulé » retirés du tableau de bord et de la page Santé hors démo.
- Limite : seul le contact du service est vérifié, pas la qualité des détections.

## 28/11/2026 : notifications push aux administrateurs
- Nouvel SOS, nouvelle détection caméra ou nouveau signalement témoin : message FCM envoyé après la réponse, sans nom ni position. Un échec d'envoi ne bloque rien.
- Carte « Notifications » au centre de commande (activer / désactiver) ; la déconnexion retire l'appareil. Clé publique dans VITE_FIREBASE_VAPID_KEY.
- Tests : backend 147, interface 87, règles Firestore 15. Essai de l'auteur sur PC : notification reçue sur Edge, pas sur Chrome (cause non recherchée). **Non testé** : la réception sur iPhone.

## 28/11/2026 : connexion en mode connecté
- ngrok gratuit : l'application demande la vraie réponse de l'API au lieu de la page d'avertissement (erreur « string did not match » sur iPhone).
- En-têtes admin et utilisateur : « Hello + nom » (nom du compte, sinon début de l'e-mail) au lieu de l'e-mail, et flèche de retour à la dernière page.
- iPhone : champs en 16 px pour éviter le zoom automatique de Safari (page décalée, bord droit coupé, bannière sous l'heure) ; la pastille SOS ne dit « Position active » que si une position partira ; libellés d'attente raccourcis.
- Déconnexion : la flèche retour ne revient plus aux pages du compte précédent, et les incidents chargés sont effacés de la mémoire (essayé avec les deux comptes démo).
- Mode tunnel sans cache hors ligne : le téléphone gardait l'ancienne version, car ngrok bloquait la mise à jour du service worker. La démo normale n'est pas modifiée.
- Écran de connexion : bouton pour afficher le mot de passe ; « Continuer avec Google » (hors démo, un nouveau compte a le rôle utilisateur).
- Tests, lint et construction vérifiés ; écran vérifié en 375 × 812. **Non testé** : une connexion Google réelle (domaine à autoriser dans Firebase).

## 28/11/2026 : affichage sur téléphone et pages d'information
- Détail d'incident plein écran sur téléphone ; en-têtes admin et utilisateur plus courts ; nom de la personne dans l'historique de la vidéo (démo) ; nom d'une caméra donné seulement à moins de 300 m.
- « Performance et conformité » reprend les mesures documentées avec leurs limites ; « Détection » ne mentionne plus MoViNet.
- Vérifié en émulation 375 × 812 et en 1440 × 860. **Non revérifié sur l'iPhone.**

## 27/11/2026 : test sur téléphone par tunnel
- Mode `tunnel` (`web/.env.tunnel`) : API relative `/api` relayée par le serveur d'aperçu, WebSocket compris ; domaines ngrok acceptés ; le service worker n'intercepte pas `/api`.
- iPhone : icône d'écran d'accueil, `viewport-fit=cover` ; titre et description sans « données simulées » hors démo.
- `scripts/tunnel.ps1` lance backend, interface, service IA et tunnel ; marche à suivre dans `docs/TUNNEL.md`.
- Vérifié en local sans tunnel. **Non testé** : tunnel réel et téléphone.

## 27/11/2026 : incidents automatiques arrêtés par défaut
- Le simulateur du mode démo ne démarre plus seul : bouton « Activer la démo » / « Arrêter » ; la réinitialisation le laisse arrêté. Les boutons « + type » restent disponibles. Les SOS et signalements envoyés par un utilisateur sont toujours reçus.

## 27/11/2026 : avis de l'IA sur les vidéos de témoins (lot 2)
- `ai/vigilis_ai/witness.py` (à lancer sur le PC du backend : `venv\Scripts\python.exe -m vigilis_ai.witness`, clé de `ai/.env`) : prend les vidéos en attente, applique les modèles incendie, violence (A par défaut) et chute avec les règles existantes (aucun seuil nouveau), renvoie un avis, efface sa copie temporaire. Rien ne sort du PC.
- Interface : avis par type dans le détail, mention « IA : … » dans la liste quand une règle complète est remplie, alerte si le type diffère du type déclaré. L'IA ne décide de rien et ne change pas l'ordre de la file. Mode démo : pas d'analyse.
- Essai de fonctionnement du 27/11 (**ce n'est pas une évaluation** : quelques vidéos, une seule lecture, aucun réglage), CPU :
  - temps de calcul : environ 11 s pour 5 à 7 s de vidéo, 16 s pour 8 s, 28 s pour 20 s (modèles déjà chargés) ;
  - image fixe de feu tirée de l'entraînement D-Fire : feu détecté (vérifie le branchement seulement) ;
  - vidéo sans feu D-Fire FP1 : aucune détection ;
  - chute GMDCSA24 `Subject 1/Fall/01` (6,8 s) : **non détectée**. Avec 5 s d'immobilité exigées, une chute ne peut être détectée sur une vidéo courte que si elle survient tout au début ;
  - violence jouée AIRTLab `violent/cam1/1` (entraînement, 4,8 s), modèle A : **non détectée** (probabilité 0,39 pour un seuil de 0,5).
- Tests : 136 backend, 190 IA, 65 frontend ; circuit HTTP envoi, analyse, lecture admin essayé avec les vrais modèles et un dépôt en mémoire. **Non testé** : vrai Firestore, vidéo de téléphone.

## 27/11/2026 : signalement par un témoin (lot 1, sans IA)
- Utilisateur : page « Signaler un incident » (vidéo de 15 s au plus, nature obligatoire, accord d'entraînement décoché par défaut). La fiche part avant la vidéo. Retrait de l'accord dans « Alertes ».
- Administrateur : ligne « témoin », vidéo chargée à la demande (son coupé, pas de lecture automatique, pas de bouton de téléchargement), « Confirmer », « Corriger », « Fausse alerte ». Les signalements à vérifier sont classés après les SOS et avant les détections.
- Stockage : fichiers dans `backend/data/videos` (ignoré par Git, `VIDEOS_DIR` pour changer), fiche d'expiration à côté ; suppression après 7 jours sans accord (au démarrage, toutes les heures, à chaque envoi et lecture). Métadonnées dans Firestore ; règles inchangées. Mode démo : vidéos dans le navigateur (IndexedDB).
- Limites : la durée de 15 s est contrôlée par le navigateur seulement (le serveur contrôle la taille et le format) ; vidéos non chiffrées sur le disque, visages non floutés ; la position est celle du témoin ; aucun export du jeu de données pour l'instant ; aucune analyse IA (lot 2).
- Tests : 133 backend, 64 frontend, linter et build ; parcours contrôlé en mode démo avec une vidéo dessinée (aucune personne). **Non testé** : mode connecté dans le navigateur, vrai Firestore, téléphone.

## 27/11/2026 : SOS avec situation et position en direct
- Corrigé : en mode connecté, quand le GPS échouait, le SOS partait avec la position simulée du centre de la démo. Il part maintenant sans position et l'utilisateur en est informé (`lib/position.ts`) ; la position simulée ne sert plus qu'en mode démo.
- Utilisateur : après l'envoi (inchangé, sans IA), choix facultatif « Braquage », « Enlèvement » ou « On me suit » ; position GPS réelle envoyée pendant que le SOS est ouvert (toutes les 5 s en mouvement, 15 s sinon, 2 h au plus) ; écran maintenu allumé si le navigateur le permet ; « écran discret » noir. Texte de consentement mis à jour.
- Administrateur : situation dans la liste et le détail, trace en pointillés, âge de la dernière position (« plus de signal » après 30 s), indice « en mouvement / position fixe ».
- Alerte : champs `situation`, `positionAt`, `trail` ; journal : nouveau type `situation`. Les positions ne sont ni journalisées ni écrites dans les logs. Règles Firestore inchangées (lecture par l'admin et l'auteur).
- Limite : application web, le suivi s'arrête téléphone verrouillé ou application en arrière-plan. Un suivi en arrière-plan relève d'une application mobile native (perspective).
- Tests : 124 backend, 57 frontend, linter et build. Parcours contrôlé en mode démo avec une position GPS simulée par le navigateur. **Non testé** : mode connecté, vrai Firestore, vrai téléphone.

## 27/11/2026 : journal d'activité paginé et file d'incidents sur toute la hauteur
- Backend : `app/audit.py` et `POST /logs/search` (filtres, tri, pages) à la place de `GET /logs`. Recherche et acteur dans le corps de la requête, pas dans l'adresse. Backend et frontend doivent être mis à jour ensemble.
- Frontend : le journal n'est plus chargé avec le reste du tableau de bord. La page Journal demande une page (25, 50 ou 100 lignes), le détail d'un incident demande son seul historique (50 actions au plus). Au-delà de la page 1, la liste est figée pour ne pas se décaler. L'export CSV reprend toutes les lignes filtrées, lues par 100. Mode démo : mêmes règles (`lib/logQuery.ts`).
- Mesure sur données synthétiques : réponse de 93 001 octets (500 lignes) avant, 4 728 octets (25 lignes) après. Les lectures Firestore ne changent pas : le backend garde toujours les 500 entrées récentes en mémoire ; les entrées plus anciennes ne sont pas consultables, comme avant.
- Centre de commande : la liste des incidents occupe toute la hauteur à droite, la frise des 24 h passe sous la carte, lignes plus compactes avec description.
- Tests : 118 backend, 54 frontend, linter et build ; page Journal contrôlée en mode démo (Chrome sans fenêtre). **Non testé** : mode connecté avec le vrai Firestore.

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
