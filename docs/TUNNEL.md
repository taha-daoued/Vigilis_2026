# Tester sur téléphone par un tunnel depuis le PC

Une seule adresse publique (HTTPS) : `téléphone → ngrok → interface sur le PC (port 4173) → /api → backend (port 8000)`.
Les vidéos et l'analyse IA restent sur le PC. Les comptes et les alertes sont ceux du **vrai Firebase**.

## Une seule fois
1. ngrok est installé (`winget install ngrok.ngrok`, puis `ngrok update`).
2. Dans le tableau de bord ngrok, copier la commande `ngrok config add-authtoken …` et la lancer soi-même. Le jeton ne va ni dans le dépôt ni dans une discussion.
3. Noter son domaine (menu « Domains »).

## À chaque test
Fermer les anciens serveurs, puis, depuis la racine du projet :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\tunnel.ps1 -Domain votre-nom.ngrok-free.app
```

Le script construit l'interface, démarre le backend, l'interface et le service IA dans des fenêtres séparées, puis ouvre le tunnel.
`-SansIA` : sans analyse des vidéos. `-SansTunnel` : essai local sur http://127.0.0.1:4173.
Il ne modifie pas `backend/.env` : l'origine autorisée est passée au backend par une variable d'environnement.

## iPhone
1. Ouvrir l'adresse dans **Safari**, passer la page d'avertissement ngrok (« Visit Site »).
2. Partager → « Sur l'écran d'accueil » → Ajouter.
3. Ouvrir Vigilis depuis l'icône, se connecter avec un compte **utilisateur**, autoriser la localisation.
4. Sur le PC : même adresse, compte **admin**.

Si la vidéo ne se lit pas côté admin : Réglages → Appareil photo → Formats → « Le plus compatible ».

## Après le test
`Ctrl+C` dans la fenêtre du tunnel, puis fermer les autres fenêtres. Tant que le tunnel est ouvert, l'application est accessible sur Internet.

## Non vérifié (27/11/2026)
Le tunnel réel, l'installation sur iPhone, la caméra et le GPS du téléphone. Vérifié en local sans tunnel : relais `/api`, WebSocket, envoi et lecture d'une vidéo factice de 8 Mo.
