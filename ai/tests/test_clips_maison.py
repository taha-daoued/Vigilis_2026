"""Nommage des clips maison : ne jamais écraser un clip existant."""
from vigilis_ai.clips_maison import next_name


def test_premier_clip(tmp_path):
    assert next_name(tmp_path, "violence").name == "violence_0001.mp4"


def test_continue_apres_le_dernier_sans_ecraser(tmp_path):
    for n in (1, 2, 7):
        (tmp_path / f"violence_{n:04d}.mp4").write_bytes(b"x")
    assert next_name(tmp_path, "violence").name == "violence_0008.mp4"


def test_ignore_les_autres_noms(tmp_path):
    (tmp_path / "violence_abc.mp4").write_bytes(b"x")
    (tmp_path / "normal_0009.mp4").write_bytes(b"x")
    assert next_name(tmp_path, "violence").name == "violence_0001.mp4"


def test_meta_en_tete_une_seule_fois_et_colonnes(tmp_path):
    import csv
    from vigilis_ai.clips_maison import META_COLS, append_meta
    for i in (1, 2):
        append_meta(tmp_path, {"id": f"test_violence_000{i}", "classe": "violence", "split": "test", "consentement": "oui"})
    rows = list(csv.DictReader(open(tmp_path / "meta.csv", encoding="utf-8")))
    assert [r["id"] for r in rows] == ["test_violence_0001", "test_violence_0002"]
    assert tuple(rows[0].keys()) == META_COLS


def test_meta_compatible_avec_le_verificateur(tmp_path):
    """Les lignes écrites par l'enregistreur doivent passer le contrôle de colonnes de manifest.py."""
    import csv, sys
    sys.path.insert(0, "violence")
    from manifest import REQUIRED
    from vigilis_ai.clips_maison import META_COLS
    assert set(REQUIRED) <= set(META_COLS)
