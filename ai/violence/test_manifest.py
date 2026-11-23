import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manifest import check_manifest  # noqa: E402


def row(i, classe, split, cat="marche", pers="P1", lieu="salon", **kw):
    r = dict(id=i, classe=classe, split=split, categorie=cat, scene="s", lieu=lieu, personnes=pers,
             angle="face", distance_m="3", eclairage="jour", consentement="oui", licence="maison")
    r.update(kw)
    return r


def good():
    return [row("a", "violence", "train", "coup_mime"), row("b", "normal", "train", "course"),
            row("c", "violence", "test", "coup_mime", "P9", "cuisine"), row("d", "normal", "test", "course", "P9", "cuisine")]


def test_valid_manifest_has_no_error():
    errors, _ = check_manifest(good())
    assert errors == []


def test_person_shared_between_test_and_train_is_error():
    rows = good()
    rows[2]["personnes"] = "P1;P9"
    errors, _ = check_manifest(rows)
    assert any("personne « P1 »" in e for e in errors)


def test_place_shared_between_test_and_train_is_error():
    rows = good()
    rows[3]["lieu"] = "salon"
    errors, _ = check_manifest(rows)
    assert any("lieu « salon »" in e for e in errors)


def test_same_clip_in_two_splits_is_error():
    rows = good() + [row("a", "violence", "test", "coup_mime", "P9", "cuisine")]
    errors, _ = check_manifest(rows)
    assert any("présent deux fois" in e for e in errors)


def test_missing_consent_is_error():
    rows = good()
    rows[0]["consentement"] = ""
    errors, _ = check_manifest(rows)
    assert any("consentement" in e for e in errors)


def test_single_class_in_split_is_error():
    rows = [r for r in good() if not (r["split"] == "test" and r["classe"] == "normal")]
    errors, _ = check_manifest(rows)
    assert any("une seule classe" in e for e in errors)


def test_easy_negatives_only_gives_warning():
    rows = good()
    rows[1]["categorie"] = "marche"
    _, warnings = check_manifest(rows)
    assert any("négatifs difficiles" in w for w in warnings)


def test_train_val_overlap_is_only_warning():
    rows = good() + [row("e", "violence", "val", "coup_mime", "P1", "salon"), row("f", "normal", "val", "course", "P1", "salon")]
    errors, warnings = check_manifest(rows)
    assert errors == [] and any("train et val" in w for w in warnings)
