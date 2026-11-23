"""Prépare, en LOCAL, les deux dossiers à téléverser MANUELLEMENT sur Kaggle (jeux de données PRIVÉS).

  <sortie>/vigilis-code-modele/   code d'entraînement + split.csv (+ checkpoint si --avec-modele)
  <sortie>/vigilis-clips-maison/  clips des jeux train et val + manifest.csv filtré

Garde-fous :
- les clips du jeu TEST ne sont JAMAIS copiés (ni leurs lignes du manifeste) : le test reste sur le PC, verrouillé ;
- refuse de s'exécuter sans --accord-kaggle-ok (chaque personne filmée a signé un consentement qui cite Kaggle) ;
- ce script ne téléverse rien : l'envoi est fait par vous, depuis votre compte, après relecture du dossier.

Usage (depuis ai/) :
  python violence/package_kaggle.py data/clips_maison kaggle_upload --accord-kaggle-ok [--avec-modele models/videomae_best.pt]
"""
import argparse
import csv
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent
CODE_FILES = ("train_experiments.py", "trainlib.py", "clips.py", "split.csv", "airtlab_split.csv")
UPLOAD_SPLITS = ("train", "val")


def filter_rows(rows: list[dict]) -> list[dict]:
    """Ne garde que les clips autorisés à partir (train, val). Tout le reste, test compris, reste sur le PC."""
    return [r for r in rows if r["split"] in UPLOAD_SPLITS]


def package(home_dir: Path, out: Path, agreed: bool, model: Path | None = None) -> dict:
    if not agreed:
        raise SystemExit("Refus : confirmez avec --accord-kaggle-ok que chaque personne filmée a signé un consentement citant Kaggle.")
    rows = list(csv.DictReader(open(home_dir / "manifest.csv", encoding="utf-8")))
    keep = filter_rows(rows)
    clips = out / "vigilis-clips-maison"
    code = out / "vigilis-code-modele"
    clips.mkdir(parents=True, exist_ok=True)
    code.mkdir(parents=True, exist_ok=True)
    for r in keep:
        dst = clips / r["chemin"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(home_dir / r["chemin"], dst)
    with open(clips / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(keep)
    for name in CODE_FILES:
        shutil.copy2(HERE / name, code / name)
    if model is not None:
        shutil.copy2(model, code / Path(model).name)
    return {"clips": len(keep), "exclus_test": len(rows) - len(keep)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("home_dir")
    ap.add_argument("out")
    ap.add_argument("--accord-kaggle-ok", action="store_true")
    ap.add_argument("--avec-modele", default=None, help="checkpoint à joindre au jeu de code (ex. models/videomae_best.pt)")
    a = ap.parse_args()
    res = package(Path(a.home_dir), Path(a.out), a.accord_kaggle_ok, Path(a.avec_modele) if a.avec_modele else None)
    print(f"{res['clips']} clips copiés (train + val) ; {res['exclus_test']} clips de test laissés sur le PC.")
    print(f"Relisez {a.out} avant tout téléversement.")


if __name__ == "__main__":
    sys.exit(main())
