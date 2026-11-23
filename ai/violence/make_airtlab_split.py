"""Découpage figé de AIRTLab (violence jouée) en train / val / test, PAR ÉVÉNEMENT.

AIRTLab : 115 événements violents + 60 non violents, chacun filmé par 2 caméras (cam1, cam2) sous le même numéro.
Règles (décidées avant toute mesure, graine 2026) :
- les 2 clips d'un même numéro vont toujours dans le MÊME jeu (même scène vue de deux angles) ;
- on découpe en blocs de 5 numéros consécutifs (des numéros voisins viennent probablement de la même séance de tournage),
  puis on répartit les BLOCS au hasard par classe : 65 % train, 15 % val, 20 % test.
Le test n'est lu qu'une fois (voir eval_airtlab.py) ; ses lignes sont refusées à l'entraînement par trainlib.select_rows.

Usage (depuis ai/) : python violence/make_airtlab_split.py data/airtlab/violence-detection-dataset violence/airtlab_split.csv
"""
import csv
import random
import sys
from pathlib import Path

SEED = 2026
BLOCK = 5
FRACTIONS = {"test": 0.20, "val": 0.15}  # le reste = train
HARD_CLASSES = {"hug", "highfive", "jump", "friendly punch", "handgestures", "handshake"}  # négatifs qui ressemblent à de la violence


def read_classes(csv_path: Path) -> dict[int, list[str]]:
    out = {}
    for r in csv.reader(open(csv_path, encoding="utf-8"), delimiter=";"):
        if r and r[0].strip().lower().endswith(".mp4"):
            out[int(r[0].strip().split(".")[0])] = [a.strip() for a in r[1].split(",")]
    return out


def assign_blocks(event_ids: list[int], rng: random.Random) -> dict[int, str]:
    """{numéro d'événement: split}. Blocs de BLOCK numéros consécutifs, répartis au hasard."""
    ids = sorted(event_ids)
    blocks = [ids[i:i + BLOCK] for i in range(0, len(ids), BLOCK)]
    order = list(range(len(blocks)))
    rng.shuffle(order)
    n_test = round(FRACTIONS["test"] * len(blocks))
    n_val = round(FRACTIONS["val"] * len(blocks))
    split_of = {}
    for rank, b in enumerate(order):
        s = "test" if rank < n_test else "val" if rank < n_test + n_val else "train"
        for e in blocks[b]:
            split_of[e] = s
    return split_of


def build(root: Path, seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for label, folder, classes_file in ((1, "violent", "violent-action-classes.csv"), (0, "non-violent", "nonviolent-action-classes.csv")):
        classes = read_classes(root / classes_file)
        split_of = assign_blocks(sorted(classes), rng)
        for e in sorted(classes):
            hard = label == 0 and any(a in HARD_CLASSES for a in classes[e])
            for cam in ("cam1", "cam2"):
                rel = f"{folder}/{cam}/{e}.mp4"
                if (root / rel).exists():
                    rows.append({"path": rel, "label": label, "split": split_of[e], "event": f"{folder}-{e}", "cam": cam,
                                 "actions": ",".join(classes[e]), "hard": int(hard)})
    return rows


def main(root: str, out: str):
    rows = build(Path(root))
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    for s in ("train", "val", "test"):
        sub = [r for r in rows if r["split"] == s]
        print(f"{s}: {len(sub)} clips ({sum(r['label'] for r in sub)} violents, {sum(r['hard'] for r in sub)} négatifs difficiles)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
