"""Essai à part du modèle « vol » (OPear/videomae-large-finetuned-UCF-Crime, CC BY-NC 4.0). Rien n'est branché à l'application.

Usage : python theft/trial.py --sortie resultats.json vol=video1.mp4 normal=video2.mp4 ...
Le modèle est lu sur le disque (ai/models/theft_opear), sans réseau et sans code distant.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import torch
from transformers import VideoMAEForVideoClassification, VideoMAEImageProcessor

AI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AI / "violence"))
from clips import sample_indices  # noqa: E402
from scoring import theft_probability, verdict, windows  # noqa: E402

MODEL_DIR = AI / "models" / "theft_opear"


def read_window(cap, start: int, end: int):
    frames = []
    for i in sample_indices(end - start, 16, False):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(start + i))
        ok, frame = cap.read()
        if ok:
            frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        elif frames:
            frames.append(frames[-1])
    if not frames:
        return None
    return frames + [frames[-1]] * (16 - len(frames))


def analyse(path: str, model, processor) -> dict:
    cap = cv2.VideoCapture(path)
    total, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS) or 25.0
    scores, tops, started = [], [], time.perf_counter()
    for start, end in windows(total, fps):
        frames = read_window(cap, start, end)
        if frames is None:
            continue
        with torch.inference_mode():
            probs = model(**processor(frames, return_tensors="pt")).logits.softmax(-1)[0].tolist()
        scores.append(theft_probability(probs, model.config.id2label))
        best = max(range(len(probs)), key=probs.__getitem__)
        tops.append(f"{model.config.id2label[best]} {probs[best]:.2f}")
    cap.release()
    if not scores:
        raise ValueError("aucune image lisible")
    took = time.perf_counter() - started
    return {**verdict(scores), "scores": [round(s, 3) for s in scores], "classes": tops, "duree_video_s": round(total / fps, 1),
            "calcul_s": round(took, 1), "calcul_par_fenetre_s": round(took / len(scores), 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+", help="etiquette=chemin")
    ap.add_argument("--sortie", required=True)
    args = ap.parse_args()
    processor = VideoMAEImageProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
    model, info = VideoMAEForVideoClassification.from_pretrained(
        MODEL_DIR, local_files_only=True, use_safetensors=True, output_loading_info=True)
    # Des poids manquants seraient tirés au hasard : les résultats n'auraient aucun sens.
    print("poids manquants :", len(info["missing_keys"]), "| inattendus :", len(info["unexpected_keys"]))
    print("exemples :", list(info["missing_keys"])[:5], list(info["unexpected_keys"])[:5], flush=True)
    model.eval()
    rows = []
    for item in args.videos:
        label, path = item.split("=", 1)
        try:
            row = {"etiquette": label, "video": Path(path).name, **analyse(path, model, processor)}
        except Exception as error:  # noqa: BLE001 : une vidéo illisible n'arrête pas l'essai
            row = {"etiquette": label, "video": Path(path).name, "erreur": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        Path(args.sortie).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
