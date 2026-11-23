"""Étape 3 : expériences d'entraînement B, C, D, E (A = référence, aucun entraînement : checkpoint actuel).

Une variable change à chaque pas :
  B  RLVS + clips maison (train), échantillonnage simple, miroir seulement
  C  = B + négatifs difficiles et clips maison tirés plus souvent
  D  = C + augmentations (recadrage/échelle, luminosité, flou ou JPEG, fenêtre temporelle plus courte)
  E  = D + couches basses gelées, LR décroissant par couche, label smoothing

Sécurité : seuls les jeux `train` et `val` sont lus (le test, RLVS ou maison, est refusé par trainlib.select_rows).
Le modèle retenu à chaque époque est choisi sur la VALIDATION (moyenne des F1 par source : rlvs, home).
Les clips maison NE SORTENT PAS du PC : lancer en local (CPU) ou, sur Kaggle, seulement après nouvel accord écrit.

Avant tout lancement long, MESURER :   python violence/train_experiments.py --exp B --measure
Lancement :                            python violence/train_experiments.py --exp D --out runs/D
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import trainlib as T  # noqa: E402
from clips import sample_indices  # noqa: E402

BASE = "MCG-NJU/videomae-base-finetuned-kinetics"
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
SEED = 2026
LR = 2e-5  # plus bas que le premier affinage (5e-5) : on repart d'un modèle déjà affiné

B = dict(hard_weight=1.0, aug={"flip": True}, min_frac=1.0, freeze_below=0, decay=1.0, smoothing=0.0)
C = {**B, "hard_weight": 3.0}
D = {**C, "aug": {"flip": True, "crop": 0.6, "light": True, "degrade": True}, "min_frac": 0.4}
E = {**D, "freeze_below": 4, "decay": 0.9, "smoothing": 0.1}
EXPERIMENTS = {"B": B, "C": C, "D": D, "E": E}


def read_frames(path: str) -> np.ndarray:
    """Toutes les images du clip en RGB 224x224 (clips courts : quelques dizaines de Mo au plus)."""
    cap = cv2.VideoCapture(path)
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(cv2.cvtColor(cv2.resize(f, (224, 224)), cv2.COLOR_BGR2RGB))
    cap.release()
    if not out:
        raise RuntimeError(f"clip illisible : {path}")
    return np.stack(out)


def to_tensor(frames16: np.ndarray):
    import torch
    x = (frames16.astype(np.float32) / 255.0 - MEAN) / STD
    return torch.from_numpy(x).permute(0, 3, 1, 2)  # (16, 3, 224, 224)


def make_dataset(rows, train: bool, cfg: dict, seed: int):
    import torch

    class DS(torch.utils.data.Dataset):
        def __len__(self):
            return len(rows)

        def __getitem__(self, i):
            r = rows[i]
            frames = read_frames(r["path"])
            if train:
                rng = np.random.default_rng([seed, i, int(time.time() * 1000) % 100000])
                idx = T.temporal_indices(len(frames), 16, rng, cfg["min_frac"])
                clip = T.augment_frames(frames[idx], rng, cfg["aug"])
            else:
                clip = frames[sample_indices(len(frames), 16, False)]  # mêmes images à chaque évaluation
            return to_tensor(clip), r["label"]

    return DS()


def f1_binary(y_true, y_pred):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return 2 * prec * rec / (prec + rec) if prec + rec else 0.0, prec, rec


def evaluate(model, rows, device, batch, workers=0):
    """Métriques de validation par source (rlvs, home) et score de sélection = moyenne des F1 par source."""
    import torch
    ds = make_dataset(rows, False, B, SEED)
    loader = torch.utils.data.DataLoader(ds, batch_size=batch, num_workers=workers)
    model.eval()
    probs = []
    with torch.no_grad():
        for x, _ in loader:
            probs += torch.softmax(model(pixel_values=x.to(device)).logits, dim=1)[:, 1].cpu().tolist()
    res = {}
    for src in sorted({r["source"] for r in rows}):
        ids = [i for i, r in enumerate(rows) if r["source"] == src]
        y = [rows[i]["label"] for i in ids]
        pred = [int(probs[i] >= 0.5) for i in ids]
        f1, prec, rec = f1_binary(y, pred)
        res[src] = {"n": len(ids), "f1": round(f1, 4), "precision": round(prec, 4), "recall": round(rec, 4)}
    res["selection_score"] = round(float(np.mean([v["f1"] for v in res.values()])), 4)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exp", required=True, choices=sorted(EXPERIMENTS))
    ap.add_argument("--init", default="models/videomae_best.pt")
    ap.add_argument("--rlvs-dir", default="data/rlvs")
    ap.add_argument("--home-dir", default="data/clips_maison")
    ap.add_argument("--out", default=None)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--accum", type=int, default=8, help="taille effective du lot = batch x accum")
    ap.add_argument("--draws-per-epoch", type=int, default=240, help="nombre de clips tirés par époque (RLVS + maison)")
    ap.add_argument("--home-share", type=float, default=0.5, help="part visée des clips maison dans les tirages")
    ap.add_argument("--val-rlvs-limit", type=int, default=100, help="sous-ensemble fixe de la validation RLVS (CPU lent)")
    ap.add_argument("--patience", type=int, default=2)
    ap.add_argument("--measure", action="store_true", help="chronomètre 3 pas puis s'arrête (à faire avant un long entraînement)")
    ap.add_argument("--kaggle", action="store_true", help="RLVS lu depuis /kaggle/input, sorties dans /kaggle/working")
    ap.add_argument("--split-csv", default=str(HERE / "split.csv"))
    ap.add_argument("--airtlab-dir", default=None, help="AIRTLab (violence-detection-dataset) ; Kaggle : dossier du clone")
    ap.add_argument("--airtlab-csv", default=str(HERE / "airtlab_split.csv"))
    args = ap.parse_args()
    cfg = EXPERIMENTS[args.exp]
    out = Path(args.out or (f"/kaggle/working/runs/{args.exp}" if args.kaggle else f"runs/{args.exp}"))

    import torch
    from transformers import VideoMAEForVideoClassification
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    rlvs_dir, home_manifest = Path(args.rlvs_dir), Path(args.home_dir) / "manifest.csv"
    split_csv = Path(args.split_csv)
    air = dict(airtlab_csv=Path(args.airtlab_csv), airtlab_root=Path(args.airtlab_dir)) if args.airtlab_dir else {}
    train_rows = T.select_rows("train", split_csv, rlvs_dir, home_manifest, kaggle=args.kaggle, **air)
    val_rows = T.select_rows("val", split_csv, rlvs_dir, home_manifest, kaggle=args.kaggle, **air)
    rl = T.balanced_subset([r for r in val_rows if r["source"] == "rlvs"], args.val_rlvs_limit)  # moitié par classe, figé
    val_rows = rl + [r for r in val_rows if r["source"] != "rlvs"]
    n_home = sum(r["source"] != "rlvs" for r in train_rows)  # sources « jouées » : airtlab et/ou clips maison
    n_rlvs = len(train_rows) - n_home
    if n_home == 0:
        print("ATTENTION : aucun clip hors RLVS (AIRTLab ou maison) en train : l'expérience sera RLVS seul.")
    home_w = (args.home_share / (1 - args.home_share)) * n_rlvs / n_home if n_home else 1.0
    weights = T.sample_weights(train_rows, cfg["hard_weight"], home_w)

    model = VideoMAEForVideoClassification.from_pretrained(
        BASE, num_labels=2, id2label={0: "normal", 1: "violence"}, label2id={"normal": 0, "violence": 1},
        ignore_mismatched_sizes=True)
    model.load_state_dict(torch.load(args.init, map_location="cpu"))
    model.to(device)
    groups = T.param_groups(model.named_parameters(), LR, cfg["decay"], cfg["freeze_below"])
    opt = torch.optim.AdamW(groups, weight_decay=0.05)
    loss_fn = torch.nn.CrossEntropyLoss(label_smoothing=cfg["smoothing"])

    sampler = torch.utils.data.WeightedRandomSampler(weights, args.draws_per_epoch, replacement=True,
                                                     generator=torch.Generator().manual_seed(SEED))
    workers = 4 if args.kaggle else 0
    loader = torch.utils.data.DataLoader(make_dataset(train_rows, True, cfg, SEED), batch_size=args.batch,
                                         sampler=sampler, num_workers=workers, drop_last=True)

    use_amp = device == "cuda"  # précision mixte sur GPU seulement
    scaler = torch.amp.GradScaler(enabled=use_amp)

    def train_step(x, y, step):
        with torch.autocast(device, dtype=torch.float16, enabled=use_amp):
            loss = loss_fn(model(pixel_values=x.to(device)).logits.float(), y.to(device)) / args.accum
        scaler.scale(loss).backward()
        if (step + 1) % args.accum == 0:
            scaler.step(opt)
            scaler.update()
            opt.zero_grad()
        return loss.item() * args.accum

    if args.measure:
        model.train()
        t0 = time.time()
        for step, (x, y) in enumerate(loader):
            train_step(x, y, step)
            if step == 2:
                break
        per_step = (time.time() - t0) / 3
        n_steps = args.draws_per_epoch // args.batch
        print(f"{device} : {per_step:.1f} s par pas (lot {args.batch}) -> environ {per_step * n_steps / 60:.0f} min par époque "
              f"(+ validation de {len(val_rows)} clips) ; {args.epochs} époques : environ {per_step * n_steps * args.epochs / 3600:.1f} h")
        return

    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps({
        "exp": args.exp, "config": cfg, "args": vars(args), "seed": SEED, "lr": LR, "init": args.init,
        "device": device, "torch": torch.__version__, "python": platform.python_version(),
        "n_train": {"rlvs": n_rlvs, "airtlab_ou_maison": n_home}, "n_val": len(val_rows), "home_weight": round(home_w, 3)},
        indent=2, ensure_ascii=False), encoding="utf-8")
    best, bad, log = -1.0, 0, []
    for epoch in range(args.epochs):
        model.train()
        for step, (x, y) in enumerate(loader):
            loss = train_step(x, y, step)
            if step % 20 == 0:
                print(f"epoch {epoch} pas {step}/{len(loader)} perte {loss:.4f}", flush=True)
        m = evaluate(model, val_rows, device, args.batch, workers)
        log.append({"epoch": epoch, **m})
        print(f"epoch {epoch} VALIDATION :", m, flush=True)
        (out / "val_metrics.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        if m["selection_score"] > best:
            best, bad = m["selection_score"], 0
            torch.save(model.state_dict(), out / "best.pt")
            print("modèle enregistré", flush=True)
        else:
            bad += 1
            if bad >= args.patience:
                print("arrêt anticipé (validation)")
                break
    print("meilleur score de validation :", best)


if __name__ == "__main__":
    main()
