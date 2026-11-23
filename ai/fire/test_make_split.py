"""Découpage D-Fire : parsing des noms, blocs sans fuite, reproductibilité."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from make_split import parse, split_blocks  # noqa: E402


def noms():
    return [f"AoF{i:05d}.jpg" for i in range(1000)] + [f"WEB{i:05d}.jpg" for i in range(500)] + ["PublicDataset0001.jpg"]


def test_parse():
    assert parse("AoF00123.jpg") == ("AoF", 123)
    assert parse("WEB05403.jpeg") == ("WEB", 5403)
    assert parse("sans_numero.jpg") == ("sans_numero.jpg", 0)


def test_aucune_image_dans_les_deux_jeux_et_rien_de_perdu():
    n = noms()
    tr, va = split_blocks(n)
    assert set(tr).isdisjoint(va) and set(tr) | set(va) == set(n)


def test_blocs_entiers_pas_de_voisines_entre_train_et_val():
    tr, va = split_blocks(noms(), block=100)
    blocs_tr = {(parse(x)[0], parse(x)[1] // 100) for x in tr}
    blocs_va = {(parse(x)[0], parse(x)[1] // 100) for x in va}
    assert blocs_tr.isdisjoint(blocs_va)         # un bloc de 100 images est entièrement d'un côté


def test_reproductible_et_proportion_proche():
    a, b = split_blocks(noms(), seed=2026), split_blocks(noms(), seed=2026)
    assert a == b
    assert split_blocks(noms(), seed=1)[1] != a[1]  # une autre graine donne un autre tirage
    tr, va = a
    assert 0.05 < len(va) / (len(tr) + len(va)) < 0.35
