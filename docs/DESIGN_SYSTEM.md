# Design system Vigilis (V1 démo statique)

> Note : le skill `ui-ux-pro-max` n'a **pas** été installé (il impose un CLI npm / plugin tiers externe). Ce design system est donc rédigé à la main selon les règles du prompt (sobre, institutionnel, lisible sous stress, AA). Il pourra être revu avec le skill plus tard.

## Principes
- Moderne mais sobre : dégradés discrets, ombres douces, verre léger sur les barres de navigation (jamais porteur d'information) ; pas de néon ni d'animations lourdes.
- Sombre pour la supervision (`.theme-admin`), clair pour la PWA utilisateur.
- Un statut ou un type n'est **jamais** porté par la couleur seule : forme + libellé + icône.
- Cibles tactiles ≥ 44 px, focus visible (anneau 3 px), `prefers-reduced-motion` respecté.

## Tokens (définis dans `web/src/index.css`)
| Rôle | Clair | Sombre (admin) |
|---|---|---|
| Fond `--bg` | `#f4f6fb` | `#0b1220` |
| Surface `--surface` | `#ffffff` | `#111a2e` |
| Surface 2 | `#eef1f8` | `#1b2740` |
| Bordure | `#cbd3e3` | `#33405c` |
| Texte | `#0b1220` | `#e8edf7` |
| Texte atténué | `#46526b` | `#a3b0c8` |
| Focus | `#1d4ed8` | `#93b4fb` |
| OK / Alerte moyenne / Danger | `#15803d` / `#b45309` / `#b91c1c` | `#4ade80` / `#fbbf24` / `#f87171` |

Marque : `brand-600 #1d4ed8`, `brand-500 #2563eb`, `brand-300 #93b4fb`.

## Types d'incident (couleur + forme + glyphe + libellé)
| Type | Couleur | Forme | Glyphe |
|---|---|---|---|
| Violence | `#e11d48` | triangle | `!` |
| Chute / malaise | `#bf8a00` | carré | `↓` |
| SOS | `#7c3aed` | cercle | `S` |
| Vol (expérimental) | `#0d9488` | losange | `?` + badge « Expérimental » |

## Statuts
Nouveau `●` (danger), En cours `◐` (alerte), Clôturé `✓` (ok) : toujours icône + texte.

## Typographie
Police système (`Segoe UI`, `system-ui`, …), aucune police externe (fonctionne hors ligne). Titres en gras, corps 14-16 px.

## Composants
`.btn` (44 px minimum), `.btn-primary`, `.btn-danger`, `.card`, badges (`TypeBadge`, `StatusBadge`, `ExperimentalBadge`), marqueurs de carte (SVG forme + glyphe), toasts (`aria-live="polite"`).

## Limites connues
Contrastes choisis pour viser AA mais **non audités** avec un outil ; score Lighthouse **non mesuré**.

## V1.1 : validation de la palette des types
Palette catégorielle des 4 types vérifiée avec `validate_palette.js` du skill `dataviz` (mode sombre) : bande de luminosité, chroma, séparation daltonisme et vision normale **passent** (pire paire : chute ↔ violence, ΔE 8,5 en deutéranopie, 20,4 en vision normale ; la séparation daltonisme étant entre 6 et 8, la forme et le libellé sont obligatoires, ce qui est déjà la règle). Les anciennes valeurs `#dc2626` / `#d97706` échouaient au plancher de vision normale (ΔE 14,4) et ont été remplacées.

## Composants réutilisables ajoutés en V1.1
| Composant | Rôle |
|---|---|
| `StatusBar` | Bande d'état : nouveaux, en cours, temps moyen, caméras, service IA (Simulé). |
| `PriorityQueue` | File triée SOS → score → ancienneté, filtres, actions rapides. |
| `WaitCounter` | Compteur d'attente (minuteur partagé `useNow`) ; dépassement = ⚠ + texte + bordure. |
| `DayTimeline` | Frise 24 h : forme + couleur par type, tooltip hover/focus, pics regroupés. |
| `ResolutionDialog` | `<dialog>` natif : Confirmé / Fausse alerte obligatoire, focus géré, Échap annule. |
| `IncidentDetail` | Image + squelette simulé, score + fenêtres (seuil visible), mini-carte, proches, historique. |
| `LiveMap` / `MiniMap` | Carte Leaflet avec fond de repli sans tuiles ; mini-carte non interactive. |
| `AlertTimeline` | Frise verticale Envoyée → Reçue → Prise en charge → Clôturée. |
| `Switch` | Interrupteur `role="switch"`, état écrit (● Activé / ○ Désactivé). |
| `RoleSwitcher`, `Tour` | Changement de vue sans déconnexion ; visite guidée en 3 étapes. |
| Heatmap (`AdminStats`) | Une seule teinte (sequentiel), 5 niveaux, valeur dans chaque case, légende, tableau alternatif. |
| Jauge de latence (`AdminHealth`) | Barre sobre + repère d'objectif 3 s ; étiquettes « Simulé » et « Objectif ». |
| `SimulatedBadge` / `ResolutionBadge` | Étiquette « Simulé » ; résolution avec icône et texte. |

Règle ajoutée : tout indicateur simulé porte le badge « Simulé » ; les barres sont fines (8 px) avec arrondi côté données, texte en jetons de texte (jamais la couleur de la série).

## Refonte UI du 25/11/2026
- **Boutons** : `.btn` (44 px, retour au survol et à l'appui), `.btn-primary` et `.btn-danger` en dégradé, `.btn-ghost` pour les actions secondaires.
- **Champs** : `.field` (rayon 12 px, anneau de focus de 4 px). **Cartes** : `.card` avec ombre douce, `.card-interactive` (léger relief au survol).
- **Navigation** : en-tête admin `.topbar` (verre léger, collant) avec icônes ; barre du bas utilisateur `.bottombar` à icônes, onglet actif en pastille.
- **Icônes** : `components/Icon.tsx` (SVG en ligne, décoratives ; le libellé texte reste toujours présent). Logo `BrandMark`.
- **SOS** : halo animé au repos, retour d'appui, anneau de progression inchangé (appui long de 1,5 s).
- **Accueil et connexion** : halo de fond `.hero-bg`, cartes des quatre déclencheurs d'alerte, parcours en cinq étapes. Apparition douce `.page-enter`, coupée par `prefers-reduced-motion`.
- Vérifié : 35 tests Vitest, linter et build passent ; rendu contrôlé dans le navigateur (accueil, connexion, admin, utilisateur, mobile 390 px). **Lot 2 (même jour)** : indicateurs `.stat-card`, lignes de la file de priorité `.row-item` (liseré de statut et de sélection), sélecteurs `.select`, boutons `.btn-sm`, sélecteur de vue `.segmented`, notifications `.toast`, navigation admin en icônes sous 1024 px (libellé conservé en `aria-label`). **Non fait** : audit de contraste avec un outil, Lighthouse, retouche fine de l'évaluation, de la détection, du journal et du détail d'incident.

## Lot 3 (26/11/2026) : lenteur, présentation, mode sombre
- **Centre de commande (27/11)** : la file occupe toute la hauteur à droite (en-tête avec compteurs, filtres sur deux lignes, lignes d'environ 100 px avec description), la frise passe sous la carte. 6 incidents entièrement visibles à 1440×860 et 1920×940, 4 à 1280×720. Mode clair non revérifié sur cette disposition.
- **Journal (27/11)** : pagination (25, 50, 100 lignes), barre de pages fixée en bas à partir de 640 px de large.
- **Lenteur** : le simulateur accumulait les incidents sans limite. La démo en garde 150 (400 lignes de journal), la file affiche 50 lignes puis « Afficher plus », la frise passe à une barre par heure au-delà de 40 incidents. Mesuré dans le navigateur de test avec 1 254 incidents : affichage d’un nouvel incident de 1,5 à 3,1 s avant, 0,13 à 0,22 s après ; environ 32 000 éléments dans la page avant, 1 150 après. Non mesuré en mode connecté.
- **Mode sombre** : bouton clair / sombre (accueil, connexion, admin, utilisateur), choix mémorisé ; par défaut sombre en supervision et clair ailleurs ; carte assombrie en mode sombre.
- **Présentation** : en-tête sur une ligne, indicateurs et simulateur compacts, filtres en grille 2 x 2, une seule notification à la fois.
