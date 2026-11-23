"""Mesures image par image et règle de couleur : cas calculés à la main."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import fire_metrics as M  # noqa: E402
from baseline_hsv import fire_color_score  # noqa: E402


def test_confusion_valeurs_a_la_main():
    y = [1, 1, 1, 0, 0, 0, 0]
    s = [0.9, 0.7, 0.2, 0.6, 0.1, 0.1, 0.4]
    m = M.confusion(y, s, 0.5)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (2, 1, 1, 3)
    assert m["recall"] == round(2 / 3, 4) and m["precision"] == round(2 / 3, 4) and m["specificity"] == 0.75


def test_seuil_exact_compte_comme_positif():
    assert M.confusion([1], [0.5], 0.5)["tp"] == 1


def test_auc_parfait_inverse_et_egalites():
    assert M.auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert M.auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0
    assert M.auc([0, 1], [0.5, 0.5]) == 0.5
    assert math.isnan(M.auc([1, 1], [0.2, 0.3]))


def test_wilson_encadre_la_proportion():
    lo, hi = M.wilson(8, 10)
    assert 0.4 < lo < 0.8 < hi < 1.0
    assert M.wilson(0, 0) == (0.0, 1.0)


def test_meilleur_seuil_f1_separe_deux_groupes():
    y = [0, 0, 0, 1, 1, 1]
    s = [0.1, 0.2, 0.3, 0.7, 0.8, 0.9]
    assert M.best_threshold_f1(y, s)["f1"] == 1.0


def test_labels_of_lit_les_classes(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "labels").mkdir()
    (tmp_path / "labels" / "a.txt").write_text("1 0.5 0.5 0.2 0.2\n0 0.3 0.3 0.1 0.1\n", encoding="utf-8")
    (tmp_path / "labels" / "b.txt").write_text("", encoding="utf-8")
    assert M.labels_of(str(tmp_path / "images" / "a.jpg")) == {0, 1}
    assert M.labels_of(str(tmp_path / "images" / "b.jpg")) == set()
    assert M.labels_of(str(tmp_path / "images" / "absent.jpg")) == set()


def test_couleur_flamme_orange_vif_contre_ciel_et_gris():
    orange = np.zeros((120, 160, 3), np.uint8)
    orange[:] = (0, 140, 255)           # BGR : orange vif
    ciel = np.zeros((120, 160, 3), np.uint8)
    ciel[:] = (230, 180, 120)           # bleu clair
    gris = np.full((120, 160, 3), 128, np.uint8)
    assert fire_color_score(orange) > 0.9
    assert fire_color_score(ciel) == 0.0 and fire_color_score(gris) == 0.0
