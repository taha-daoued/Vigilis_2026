"""Découpage de D-Fire : le jeu `test` officiel est gardé tel quel (verrouillé) ; la VALIDATION est prise dans `train`.

Les images de D-Fire sont des images consécutives de vidéos (AoF00000, AoF00001...) : deux images voisines sont
presque identiques. Pour éviter qu'une image de validation ait une jumelle dans l'entraînement, on découpe par
BLOCS de `block` images consécutives (même source), tirés au hasard (graine 2026), et non image par image.

Sorties (dans le dossier D-Fire) : train.txt, val.txt, test.txt (chemins d'images), dfire.yaml (pour Ultralytics).
Usage (depuis ai/) : python fire/make_split.py data/dfire
"""
import argparse
import random
import re
from pathlib import Path

SEED = 2026
NAMES = {0: "smoke", 1: "fire"}  # vérifié visuellement : classe 1 = flamme, classe 0 = fumée


def parse(name: str) -> tuple[str, int]:
    """'AoF00123.jpg' -> ('AoF', 123). Une image sans numéro garde un numéro 0 (bloc unique)."""
    m = re.match(r"(.*?)(\d+)\.[A-Za-z]+$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def split_blocks(names: list[str], val_frac: float = 0.15, block: int = 100, seed: int = SEED) -> tuple[list[str], list[str]]:
    """Sépare `names` en (train, val) par blocs de `block` images consécutives d'une même source."""
    keyed = sorted(names, key=parse)
    blocks: dict[tuple[str, int], list[str]] = {}
    for n in keyed:
        src, num = parse(n)
        blocks.setdefault((src, num // block), []).append(n)
    ids = sorted(blocks)
    random.Random(seed).shuffle(ids)
    n_val = max(1, round(len(ids) * val_frac))
    val_ids = set(ids[:n_val])
    train = [n for k in sorted(blocks) if k not in val_ids for n in blocks[k]]
    val = [n for k in sorted(blocks) if k in val_ids for n in blocks[k]]
    return train, val


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="dossier D-Fire (contient train/ et test/)")
    ap.add_argument("--val-frac", type=float, default=0.15)
    ap.add_argument("--block", type=int, default=100)
    ap.add_argument("--out", default=None, help="dossier des listes et du .yaml (défaut : le dossier D-Fire ; Kaggle : /kaggle/working/dfire)")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else root
    out.mkdir(parents=True, exist_ok=True)
    names = sorted(p.name for p in (root / "train" / "images").iterdir())
    train, val = split_blocks(names, a.val_frac, a.block)
    test = sorted(p.name for p in (root / "test" / "images").iterdir())
    for tag, folder, files in (("train", "train", train), ("val", "train", val), ("test", "test", test)):
        (out / f"{tag}.txt").write_text("\n".join((root / folder / "images" / f).as_posix() for f in files) + "\n", encoding="utf-8")
    (out / "dfire.yaml").write_text(
        f"path: {out.as_posix()}\ntrain: train.txt\nval: val.txt\ntest: test.txt\nnames:\n  0: smoke\n  1: fire\n", encoding="utf-8")
    print(f"train {len(train)} images, val {len(val)} images (blocs de {a.block}), test {len(test)} images (verrouillé)")


if __name__ == "__main__":
    main()
