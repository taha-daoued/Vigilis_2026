# Violence : nouvelles données (étape 2, 22/11/2026)

> Rien n'a été téléchargé ni entraîné. Ce document fixe les corpus possibles (licences vérifiées sur les pages officielles
> le 22/11/2026), les négatifs difficiles, le plan de tournage maison et le format du manifeste.

## 1. Corpus complémentaires : état des licences
| Corpus | Ce qu'il apporte | Licence / accès constatés | Décision |
|---|---|---|---|
| **RWF-2000** (SMIIP Lab, Duke Kunshan) | 2 000 clips de vidéosurveillance de 5 s (bagarres réelles, caméras fixes) | README GitHub : « not allowed to be modified and redistributed » et « not allowed for commercial purpose » sans l'accord du laboratoire. **Les vidéos ne sont pas disponibles sur le site pour raison de vie privée** ([GitHub](https://github.com/mchengny/RWF2000-Video-Database-for-Violence-Detection)). La fiche Hugging Face ne donne aucune licence ([fiche](https://huggingface.co/datasets/SMIIP-lab/RWF-2000)). Des miroirs Roboflow affichent d'autres licences : **non fiables, à ne pas utiliser**. | **BLOQUÉ** tant que le laboratoire n'a pas donné son accord par écrit. Demande à envoyer **par vous** (voir §5). Aucun miroir. |
| **NTU CCTV-Fights** (ROSE Lab, NTU) | 1 000 vidéos de bagarres réelles (CCTV et téléphone), avec début et fin annotés | Compte à créer, puis demande ; 30 jours pour télécharger ; mention d'attribution exigée ; **aucun texte de licence trouvé** ([page](https://rose1.ntu.edu.sg/dataset/cctvFights/)). | **À DEMANDER** (compte à créer par vous). Usage PFE non commercial à écrire noir sur blanc dans la demande. |
| **UCF-Crime** (UCF CRCV) | Classe « Fighting » en vidéosurveillance | Pas de licence officielle trouvée ; une page affiliée indique « research purposes » ; Hugging Face affiche CC0, HyperAI « Other » : **sources contradictoires** ([page UCF](https://www.crcv.ucf.edu/projects/real-world/)). | **NON RETENU pour l'instant** : la licence reste à clarifier avec les auteurs. |
| **Hockey Fight / Movies Fight** (Nievas et al.) | 1 000 clips de hockey ; 200 clips de films | Aucun texte de licence trouvé. Domaine très étroit (une seule scène) ou joué (films). | **NON RETENU** : faible intérêt pour l'intérieur et licence inconnue. |
| RLVS (déjà utilisé) | Base actuelle | CC-BY-NC-4.0 (usage académique) | Conservé tel quel, test verrouillé intact. |

Conséquence : **aucun corpus externe n'est utilisable aujourd'hui**. Le plan repose donc sur les **clips maison** (§3).
Si RWF-2000 ou CCTV-Fights sont accordés, ils entreront comme source supplémentaire avec leur propre colonne `source`.

## 2. Négatifs difficiles (à tourner et à surpondérer)
Les fausses alertes observées viennent du mouvement rapide non violent (le voleur qui entre en courant : 0,92 à 0,93).
Catégories obligatoires (au moins la moitié des clips « normal » de chaque split) :
`course` (y compris entrer en courant dans le champ), `sport` (squats, boxe sur sac sans personne en face, ballon),
`danse`, `jeu_bras` (jeu avec les bras sans geste d'attaque), `embrassade`, `poussee_amicale` (en riant),
`chute` (chute jouée, sans choc), `foule` (plusieurs personnes qui se croisent ou se bousculent sans geste agressif).
Compléter avec des normaux simples : `marche`, `discussion`, `poignee_main`, `porter_objet`, `s_asseoir`.

## 3. Plan de tournage maison (consentement écrit, rien ne sort du PC)
Règles reprises de `docs/PROTOCOLE_VIDEOS_MAISON.md` : violence **jouée sans contact**, consentement écrit de chaque
personne (date, usage, suppression à la demande, noms **hors dépôt**), pas de mineurs, pas de tiers reconnaissables.

| Jeu | Minimum | Cible | Violence / normal |
|---|---|---|---|
| train | 30 | 50 | moitié / moitié |
| val | 10 | 20 | moitié / moitié |
| **test verrouillé** | **20** | **30** | moitié / moitié |
| **Total** | **60** | **100** | |

Diversité à couvrir dans chaque jeu (autant que possible) :
- **Lieux** : au moins 3 (salon, couloir, cuisine, cour, escalier…). Un lieu ne sert qu'à un seul jeu (test en priorité).
- **Personnes** : une paire ou un groupe distinct par jeu (voir contrainte plus bas).
- **Angles** : face, de haut (caméra à plus de 2,2 m, comme une vraie vidéosurveillance), de côté.
- **Distances** : 2, 4 et 6 m. **Éclairage** : jour, lampe le soir, contre-jour léger.
- **Violence jouée** (`categorie`) : `coup_mime`, `bousculade`, `saisie_bras`, `poussee_retenue`, `bagarre_sol_mime`,
  1 ou 2 agresseurs, vitesses variées. Clips de 6 s, 15 images/s (outil `vigilis_ai.clips_maison`).

**Contrainte de faisabilité (à valider avec vous)** : la règle « une personne ne sert qu'à un jeu » demande au moins
**3 groupes différents** de personnes consentantes. Le vérificateur est strict seulement pour le **test** (aucune
personne ni aucun lieu partagé avec train ou val : erreur) et simplement avertisseur entre train et val. Si vous avez moins de
personnes, la seule règle que je ne propose pas d'assouplir est celle du test.

Les clips d'**essai déjà existants** (2 webcam, café) restent hors de tous les jeux.

## 4. Manifeste
- Description à la main : `ai/data/clips_maison/meta.csv` (modèle : [meta_modele.csv](../ai/violence/meta_modele.csv)),
  colonnes `id, classe, split, categorie, scene, lieu, personnes, angle, distance_m, eclairage, consentement, licence`
  (le fichier du clip porte le nom `id.mp4`). L'outil d'enregistrement nomme maintenant les clips `<jeu>_<classe>_NNNN.mp4`
  (ex. `test_violence_0001.mp4`) et accepte `--split train|val|test` : les noms sont uniques entre jeux.
- Génération et contrôle : `venv\Scripts\python.exe violence\manifest.py data\clips_maison` ajoute `chemin, duree_s, fps,
  resolution`, écrit `manifest.csv` et **échoue** si : un clip est décrit deux fois ou sans fichier, consentement absent,
  une seule classe dans un jeu, une personne ou un lieu partagé entre test et train/val.
  Avertissements : classes déséquilibrées, moins de la moitié de négatifs difficiles, chevauchement train/val.
- Tests : `violence/test_manifest.py` (8 tests réussis le 22/11/2026).
- Pour RLVS, le manifeste existant (`violence/split.csv`) est conservé sans changement. **Limite connue** : son découpage est
  fait par fichier, pas par scène (cause C3 : à vérifier sans toucher au test).

## 5. Demande à envoyer vous-même (je ne l'envoie pas)
Écrire au SMIIP Lab (contact indiqué sur le dépôt GitHub de RWF-2000) : PFE académique non commercial, usage = affinage
local d'un modèle de détection de violence, aucune redistribution des vidéos ni du modèle, résultats cités avec la
référence du jeu. Même démarche pour CCTV-Fights via le compte ROSE Lab. **Ne pas utiliser de copie trouvée ailleurs.**

## 6. Ce qui reste bloquant avant l'étape 3
1. Tourner **au moins 60 clips** consentis (dont 20 de test) : c'est à vous de le faire ; je prépare les commandes.
2. Dire combien de personnes consentantes sont disponibles (3 groupes ou moins).
3. Décider d'envoyer ou non les deux demandes de corpus (§5).

## 7. Mise à jour du 22/11/2026 : AIRTLab remplace les clips maison
Décision : pas de clips maison ; jeu en ligne gratuit **AIRTLab** ([dépôt](https://github.com/airtlab/A-Dataset-for-Automatic-Violence-Detection-in-Videos),
« freely released for research and educational purposes », à citer : Bianculli et al., Data in Brief, 2020). Cloné en local dans
`ai/data/airtlab/` (ignoré par git, 350 clips, 1920x1080, 30 fps, environ 2,1 Go avec l'historique git).
- **Découpage** (`violence/make_airtlab_split.py`, graine 2026, `violence/airtlab_split.csv`) : par événement, les 2 caméras d'un même
  numéro dans le même jeu, blocs de 5 numéros consécutifs répartis au hasard. Résultat : **train 230 clips** (150 violents, 46 négatifs
  difficiles), **val 50** (30 violents, 20 négatifs), **test 70** (50 violents, 20 négatifs, dont 14 difficiles). 3 tests.
- **Hypothèse non prouvée** : cam1 et cam2 d'un même numéro montrent la même scène. Seul indice mesuré : durées identiques (écart
  médian 0). Le découpage reste sûr si l'hypothèse est fausse (il groupe les deux caméras de toute façon).
- **Limites** : 2 positions de caméra, acteurs probablement peu nombreux et communs aux jeux (le test n'est pas indépendant des personnes) ;
  pas de scène « entrer en courant » ; clips de 5,6 s tournés en intérieur. Les chiffres AIRTLab ne se généralisent pas à une autre salle.
- **Référence A mesurée sur la VALIDATION AIRTLab** (50 clips, seuil 0,5, modèle actuel, `eval_airtlab.py`, aucun test lu) :
  rappel **86,7 %** (26/30), **13 fausses alertes sur 20 clips non violents** (spécificité **35 %**), précision 66,7 %, F1 0,754, AUC 0,768.
  Faux positifs : câlins 6/6, tapes dans la main 4/4, sauts 4/4, saluts 7/8, poignées de main 2/2, gestes des mains 3/10 ;
  les violences sont bien détectées (bagarre 20/20, coups de poing 8/8, mais coup de massue 4/6, gifle 3/4).
  C'est la **première mesure chiffrée du défaut observé** : le modèle confond mouvement rapproché entre deux personnes et violence.
  Fichiers : `reports/data/airtlab_val_A.json`, `airtlab_val_A_scores.csv`.
- **Entraînement** : sur Kaggle, AIRTLab se clone dans le notebook (`git clone`, Internet activé), rien de personnel n'est envoyé ;
  seuls le code et `videomae_best.pt` (329 Mo) sont à téléverser par vous en jeu privé. `train_experiments.py` accepte `--airtlab-dir`.
