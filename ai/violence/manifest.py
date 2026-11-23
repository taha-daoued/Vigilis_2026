"""Manifeste des clips maison de violence + vérification des règles de découpage (étape 2).

Les clips restent sur le PC (ai/data/clips_maison/, ignoré par git). Ce script ne lit que leurs métadonnées
(durée, cadence, résolution) et le fichier de description rempli à la main `meta.csv`.

meta.csv (une ligne par clip, colonnes obligatoires) :
  id, classe (violence|normal), split (train|val|test), categorie, scene, lieu, personnes (codes séparés par ;),
  angle, distance_m, eclairage, consentement (oui), licence
`categorie` : pour normal = course, sport, danse, jeu_bras, embrassade, poussee_amicale, chute, foule, marche, discussion...
              pour violence = coup_mime, bousculade, saisie_bras, poussee_retenue, bagarre_sol_mime...

Usage (depuis ai/) : python violence/manifest.py data/clips_maison  -> écrit manifest.csv et affiche les problèmes.
"""
import csv
import sys
from pathlib import Path

REQUIRED = ("id", "classe", "split", "categorie", "scene", "lieu", "personnes", "angle", "distance_m",
            "eclairage", "consentement", "licence")
HARD_NEGATIVES = {"course", "sport", "danse", "jeu_bras", "embrassade", "poussee_amicale", "chute", "foule"}


def check_manifest(rows: list[dict]) -> tuple[list[str], list[str]]:
    """Retourne (erreurs, avertissements). Une erreur bloque l'entraînement ou la mesure."""
    errors, warnings = [], []
    seen = {}
    for r in rows:
        for c in REQUIRED:
            if not (r.get(c) or "").strip():
                errors.append(f"{r.get('id', '?')}: colonne « {c} » vide")
        if r.get("consentement", "").strip().lower() != "oui":
            errors.append(f"{r.get('id', '?')}: consentement non confirmé")
        if r.get("classe") not in ("violence", "normal"):
            errors.append(f"{r.get('id', '?')}: classe invalide")
        if r.get("split") not in ("train", "val", "test"):
            errors.append(f"{r.get('id', '?')}: split invalide")
        if r["id"] in seen:  # même clip dans deux lignes (donc possiblement deux splits)
            errors.append(f"{r['id']}: présent deux fois ({seen[r['id']]} et {r['split']})")
        seen[r["id"]] = r["split"]

    def values(split, col):
        out = set()
        for r in rows:
            if r["split"] == split:
                out |= {v.strip() for v in r[col].split(";") if v.strip()}
        return out

    # Test verrouillé : aucune personne ni aucun lieu partagé avec train ou val (règle de l'étape 2).
    for col, nom in (("personnes", "personne"), ("lieu", "lieu")):
        t = values("test", col)
        for other in ("train", "val"):
            for v in sorted(t & values(other, col)):
                errors.append(f"{nom} « {v} » à la fois dans test et {other}")
    # Entre train et val : même exigence, mais seulement un avertissement (peu de personnes disponibles).
    for col, nom in (("personnes", "personne"), ("lieu", "lieu")):
        for v in sorted(values("train", col) & values("val", col)):
            warnings.append(f"{nom} « {v} » à la fois dans train et val (validation moins indépendante)")

    for s in ("train", "val", "test"):
        sub = [r for r in rows if r["split"] == s]
        if not sub:
            continue
        v = sum(r["classe"] == "violence" for r in sub)
        n = len(sub) - v
        if v == 0 or n == 0:
            errors.append(f"{s}: une seule classe présente")
        elif abs(v - n) > max(2, 0.2 * len(sub)):
            warnings.append(f"{s}: classes déséquilibrées ({v} violence, {n} normal)")
        durs = sum(r["classe"] == "normal" and r["categorie"] in HARD_NEGATIVES for r in sub)
        if n and durs < 0.5 * n:
            warnings.append(f"{s}: moins de la moitié des négatifs sont des négatifs difficiles ({durs}/{n})")
    return errors, warnings


def probe(path: Path) -> dict:
    """Durée, cadence, résolution d'un clip (lit seulement l'en-tête)."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
    out = {"duree_s": round(n / fps, 2) if fps else 0.0, "fps": round(fps, 1),
           "resolution": f"{int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}"}
    cap.release()
    return out


def build(root: Path) -> tuple[list[dict], list[str]]:
    """Croise les fichiers vidéo présents et meta.csv ; un fichier sans ligne de description est une erreur."""
    meta = {r["id"]: r for r in csv.DictReader(open(root / "meta.csv", encoding="utf-8"))}
    rows, problems = [], []
    for p in sorted(root.rglob("*.mp4")):
        if p.stem not in meta:
            problems.append(f"{p.name}: aucune ligne dans meta.csv")
            continue
        r = dict(meta[p.stem])
        r["chemin"] = p.relative_to(root).as_posix()
        r.update(probe(p))
        rows.append(r)
    for i in meta.keys() - {r["id"] for r in rows}:
        problems.append(f"{i}: décrit dans meta.csv mais fichier introuvable")
    return rows, problems


def main(root: str) -> None:
    rows, problems = build(Path(root))
    errors, warnings = check_manifest(rows)
    with open(Path(root) / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else REQUIRED)
        w.writeheader()
        w.writerows(rows)
    for s in ("train", "val", "test"):
        sub = [r for r in rows if r["split"] == s]
        print(f"{s}: {len(sub)} clips ({sum(r['classe'] == 'violence' for r in sub)} violence)")
    for m in problems + errors:
        print("ERREUR :", m)
    for m in warnings:
        print("avertissement :", m)
    sys.exit(1 if problems or errors else 0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
