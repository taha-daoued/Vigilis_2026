"""Briques testables (sans torch) de l'étape 3 : choix des données, augmentations, poids, groupes de LR.

Règles codées ici (pas seulement écrites) :
- le jeu `test` (RLVS ou maison) ne peut JAMAIS être demandé pour l'entraînement : `select_rows` lève une erreur ;
- les augmentations s'appliquent après le découpage, uniquement à l'entraînement.
"""
import csv
from pathlib import Path

import cv2
import numpy as np

ALLOWED_SPLITS = ("train", "val")
HARD_NEGATIVES = {"course", "sport", "danse", "jeu_bras", "embrassade", "poussee_amicale", "chute", "foule"}


# ---------------------------------------------------------------- données
def rlvs_local_path(rlvs_dir: Path, split: str, csv_path: str) -> Path:
    """split.csv donne le chemin Kaggle ; en local les clips sont dans clips_<split>/<Dossier>_<nom>.mp4."""
    p = Path(csv_path)
    return rlvs_dir / f"clips_{split}" / f"{p.parent.name}_{p.name}"


def select_rows(split: str, rlvs_csv: Path, rlvs_dir: Path, home_manifest: Path | None, sources=("rlvs", "home", "airtlab"),
                kaggle: bool = False, airtlab_csv: Path | None = None, airtlab_root: Path | None = None) -> list[dict]:
    """Lignes {path, label, source, hard} d'un jeu. `test` est refusé (verrou).
    kaggle=True : RLVS est lu tel que Kaggle le monte (/kaggle/input/<chemin de split.csv>)."""
    if split not in ALLOWED_SPLITS:
        raise ValueError(f"split « {split} » interdit pour l'entraînement (autorisés : {ALLOWED_SPLITS})")
    rows = []
    if "rlvs" in sources:
        for r in csv.DictReader(open(rlvs_csv, encoding="utf-8")):
            if r["split"] == split:
                path = f"/kaggle/input/{r['path']}" if kaggle else str(rlvs_local_path(rlvs_dir, split, r["path"]))
                rows.append({"path": path, "label": int(r["label"]),
                             "source": "rlvs", "hard": False})
    if "home" in sources and home_manifest is not None and Path(home_manifest).exists():
        root = Path(home_manifest).parent
        for r in csv.DictReader(open(home_manifest, encoding="utf-8")):
            if r["split"] == split:
                label = 1 if r["classe"] == "violence" else 0
                rows.append({"path": str(root / r["chemin"]), "label": label, "source": "home",
                             "hard": label == 0 and r["categorie"] in HARD_NEGATIVES})
    if "airtlab" in sources and airtlab_csv is not None and airtlab_root is not None:
        for r in csv.DictReader(open(airtlab_csv, encoding="utf-8")):
            if r["split"] == split:
                rows.append({"path": str(Path(airtlab_root) / r["path"]), "label": int(r["label"]), "source": "airtlab",
                             "hard": r["hard"] == "1"})
    return rows


def sample_weights(rows: list[dict], hard_weight: float = 1.0, home_weight: float = 1.0) -> list[float]:
    """Poids d'échantillonnage : négatifs difficiles et clips maison tirés plus souvent (expériences C et suivantes)."""
    return [(hard_weight if r["hard"] else 1.0) * (home_weight if r["source"] != "rlvs" else 1.0) for r in rows]


# ---------------------------------------------------------------- échantillonnage temporel et images
def temporal_indices(total: int, n: int, rng: np.random.Generator, min_frac: float = 1.0) -> np.ndarray:
    """n indices triés répartis sur une sous-fenêtre aléatoire du clip (de min_frac à 100 % de sa durée).
    Simule un clip plus court ou plus rapide : l'action occupe une autre part des 16 images."""
    if total <= 0:
        raise ValueError("vidéo vide")
    frac = rng.uniform(min_frac, 1.0)
    length = max(1, int(round(total * frac)))
    start = int(rng.integers(0, total - length + 1))
    idx = np.linspace(start, start + length - 1, n).round().astype(int)
    return np.clip(idx, 0, total - 1)


def augment_frames(frames: np.ndarray, rng: np.random.Generator, cfg: dict) -> np.ndarray:
    """frames (T,H,W,3) uint8 -> même forme. Le MÊME réglage est appliqué à toutes les images du clip."""
    out = frames
    T, H, W, _ = out.shape
    if cfg.get("flip") and rng.random() < 0.5:
        out = out[:, :, ::-1]
    if cfg.get("crop"):  # recadrage + changement d'échelle (zoom aléatoire de 60 à 100 %)
        s = rng.uniform(cfg["crop"], 1.0)
        h, w = int(H * s), int(W * s)
        y, x = int(rng.integers(0, H - h + 1)), int(rng.integers(0, W - w + 1))
        out = np.stack([cv2.resize(f[y:y + h, x:x + w], (W, H)) for f in out])
    if cfg.get("light"):  # luminosité et contraste
        a, b = rng.uniform(0.7, 1.3), rng.uniform(-25, 25)
        out = np.clip(out.astype(np.float32) * a + b, 0, 255).astype(np.uint8)
    if cfg.get("degrade") and rng.random() < 0.5:  # flou ou compression JPEG (images de vidéosurveillance)
        if rng.random() < 0.5:
            k = int(rng.choice([3, 5]))
            out = np.stack([cv2.GaussianBlur(f, (k, k), 0) for f in out])
        else:
            q = int(rng.integers(25, 60))
            out = np.stack([cv2.imdecode(cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, q])[1], 1) for f in out])
    return np.ascontiguousarray(out)


# ---------------------------------------------------------------- gel et taux d'apprentissage par couche
def layer_index(name: str, n_layers: int = 12) -> int:
    """0 = embeddings, 1..n_layers = blocs de l'encodeur, n_layers+1 = tête (couches finales)."""
    if "videomae.embeddings" in name:
        return 0
    if "encoder.layer." in name:
        return 1 + int(name.split("encoder.layer.")[1].split(".")[0])
    return n_layers + 1


def param_groups(named_params, base_lr: float, decay: float = 1.0, freeze_below: int = 0, n_layers: int = 12):
    """Groupes AdamW : LR = base_lr * decay**(profondeur depuis la tête) ; couches d'indice < freeze_below gelées
    (requires_grad=False). decay=1 et freeze_below=0 redonnent le réglage plat des expériences B à D."""
    groups = {}
    for name, p in named_params:
        i = layer_index(name, n_layers)
        if i < freeze_below:
            p.requires_grad = False
            continue
        lr = base_lr * decay ** (n_layers + 1 - i)
        groups.setdefault(i, {"params": [], "lr": lr})["params"].append(p)
    return list(groups.values())


def balanced_subset(rows: list[dict], n: int) -> list[dict]:
    """n lignes au plus, moitié de chaque classe, dans l'ordre du fichier (sous-ensemble figé).
    Correctif : prendre simplement les n premières lignes d'un fichier trié ne donnait que des clips non violents."""
    half = n // 2
    pos = [r for r in rows if r["label"] == 1][:half]
    neg = [r for r in rows if r["label"] == 0][:half]
    return neg + pos
