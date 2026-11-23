import csv
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import trainlib as T  # noqa: E402


class P:  # faux paramètre
    requires_grad = True


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def test_test_split_is_refused(tmp_path):
    with pytest.raises(ValueError):
        T.select_rows("test", tmp_path / "x.csv", tmp_path, None)


def test_select_rows_maps_local_rlvs_paths_and_home(tmp_path):
    write(tmp_path / "split.csv", ["path", "label", "split"],
          [["a/Real/NonViolence/NV_1.mp4", 0, "train"], ["a/Real/Violence/V_1.mp4", 1, "val"]])
    write(tmp_path / "manifest.csv", ["id", "chemin", "classe", "split", "categorie"],
          [["c1", "train/normal/c1.mp4", "normal", "train", "course"],
           ["c2", "test/normal/c2.mp4", "normal", "test", "course"]])
    rows = T.select_rows("train", tmp_path / "split.csv", tmp_path, tmp_path / "manifest.csv")
    assert [r["source"] for r in rows] == ["rlvs", "home"]  # le clip maison de test n'apparaît pas
    assert rows[0]["path"].endswith("clips_train" + __import__("os").sep + "NonViolence_NV_1.mp4")
    assert rows[1]["hard"] is True and rows[1]["label"] == 0


def test_weights_boost_hard_negatives_and_home():
    rows = [{"hard": False, "source": "rlvs"}, {"hard": True, "source": "home"}, {"hard": False, "source": "home"}]
    assert T.sample_weights(rows, hard_weight=3, home_weight=2) == [1, 6, 2]


def test_temporal_indices_sorted_in_range_and_shorter_window():
    rng = np.random.default_rng(0)
    for _ in range(50):
        idx = T.temporal_indices(90, 16, rng, min_frac=0.4)
        assert len(idx) == 16 and idx.min() >= 0 and idx.max() <= 89 and (np.diff(idx) >= 0).all()
    assert T.temporal_indices(90, 16, rng, min_frac=1.0).tolist() == np.linspace(0, 89, 16).round().astype(int).tolist()


def test_augment_keeps_shape_dtype_and_is_seeded():
    frames = np.random.default_rng(1).integers(0, 255, (4, 48, 64, 3), dtype=np.uint8)
    cfg = {"flip": True, "crop": 0.6, "light": True, "degrade": True}
    a = T.augment_frames(frames, np.random.default_rng(5), cfg)
    b = T.augment_frames(frames, np.random.default_rng(5), cfg)
    assert a.shape == frames.shape and a.dtype == np.uint8 and (a == b).all()
    assert (T.augment_frames(frames, np.random.default_rng(5), {}) == frames).all()  # sans option : inchangé


def test_param_groups_freeze_and_layerwise_lr():
    names = ["videomae.embeddings.x", "videomae.encoder.layer.0.w", "videomae.encoder.layer.11.w", "classifier.weight"]
    params = [(n, P()) for n in names]
    groups = T.param_groups(params, base_lr=1e-4, decay=0.5, freeze_below=2)
    assert params[0][1].requires_grad is False and params[1][1].requires_grad is False  # embeddings + bloc 0 gelés
    lrs = sorted(g["lr"] for g in groups)
    assert lrs == [1e-4 * 0.5, 1e-4]  # dernier bloc : LR x0,5 ; tête : LR de base
    flat = T.param_groups([(n, P()) for n in names], base_lr=1e-4)
    assert {g["lr"] for g in flat} == {1e-4}  # decay=1 : réglage plat


def test_kaggle_paths_and_test_still_refused(tmp_path):
    write(tmp_path / "split.csv", ["path", "label", "split"], [["datasets/x/NonViolence/NV_1.mp4", 0, "train"]])
    rows = T.select_rows("train", tmp_path / "split.csv", tmp_path, None, kaggle=True)
    assert rows[0]["path"] == "/kaggle/input/datasets/x/NonViolence/NV_1.mp4"
    with pytest.raises(ValueError):
        T.select_rows("test", tmp_path / "split.csv", tmp_path, None, kaggle=True)


def test_package_excludes_test_clips_and_needs_agreement(tmp_path):
    import package_kaggle as K
    home = tmp_path / "home"
    for s in ("train", "val", "test"):
        (home / s / "normal").mkdir(parents=True)
        (home / s / "normal" / f"{s}_normal_0001.mp4").write_bytes(b"x")
    write(home / "manifest.csv", ["id", "chemin", "classe", "split"],
          [[f"{s}_normal_0001", f"{s}/normal/{s}_normal_0001.mp4", "normal", s] for s in ("train", "val", "test")])
    with pytest.raises(SystemExit):
        K.package(home, tmp_path / "out", agreed=False)
    res = K.package(home, tmp_path / "out", agreed=True)
    assert res == {"clips": 2, "exclus_test": 1}
    assert not list((tmp_path / "out").rglob("test_normal_0001.mp4"))  # le clip de test n'a pas été copié
    kept = list(csv.DictReader(open(tmp_path / "out" / "vigilis-clips-maison" / "manifest.csv", encoding="utf-8")))
    assert {r["split"] for r in kept} == {"train", "val"}
    assert (tmp_path / "out" / "vigilis-code-modele" / "train_experiments.py").exists()


def test_airtlab_rows_selected_by_split_and_test_refused(tmp_path):
    write(tmp_path / "air.csv", ["path", "label", "split", "hard"],
          [["violent/cam1/1.mp4", 1, "train", 0], ["non-violent/cam1/1.mp4", 0, "train", 1],
           ["violent/cam1/9.mp4", 1, "test", 0]])
    write(tmp_path / "split.csv", ["path", "label", "split"], [])
    rows = T.select_rows("train", tmp_path / "split.csv", tmp_path, None, airtlab_csv=tmp_path / "air.csv", airtlab_root=tmp_path)
    assert [(r["source"], r["label"], r["hard"]) for r in rows] == [("airtlab", 1, False), ("airtlab", 0, True)]
    with pytest.raises(ValueError):
        T.select_rows("test", tmp_path / "split.csv", tmp_path, None, airtlab_csv=tmp_path / "air.csv", airtlab_root=tmp_path)


def test_balanced_subset_has_both_classes_even_if_file_is_sorted_by_class():
    rows = [{"label": 0, "path": f"n{i}"} for i in range(30)] + [{"label": 1, "path": f"v{i}"} for i in range(30)]
    sub = T.balanced_subset(rows, 10)
    assert len(sub) == 10 and sum(r["label"] for r in sub) == 5
