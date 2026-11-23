import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make_airtlab_split as M  # noqa: E402


def test_blocks_are_kept_together_and_all_splits_present():
    s = M.assign_blocks(list(range(1, 116)), random.Random(2026))
    assert set(s.values()) == {"train", "val", "test"}
    for start in range(1, 116, M.BLOCK):  # un bloc de 5 numéros consécutifs ne se coupe jamais
        assert len({s[e] for e in range(start, min(start + M.BLOCK, 116))}) == 1


def test_split_is_reproducible_and_depends_on_seed():
    a = M.assign_blocks(list(range(1, 61)), random.Random(2026))
    assert a == M.assign_blocks(list(range(1, 61)), random.Random(2026))
    assert a != M.assign_blocks(list(range(1, 61)), random.Random(7))


def test_two_cameras_of_an_event_share_the_split(tmp_path):
    for folder, n in (("violent", 10), ("non-violent", 10)):
        for cam in ("cam1", "cam2"):
            (tmp_path / folder / cam).mkdir(parents=True)
            for i in range(1, n + 1):
                (tmp_path / folder / cam / f"{i}.mp4").write_bytes(b"x")
    (tmp_path / "violent-action-classes.csv").write_text("FILE; ACTION CLASSES\n" + "".join(f"{i}.mp4;punch\n" for i in range(1, 11)))
    (tmp_path / "nonviolent-action-classes.csv").write_text("FILE; ACTION CLASSES\n" + "".join(f"{i}.mp4;hug,greet\n" for i in range(1, 11)))
    rows = M.build(tmp_path)
    by_event = {}
    for r in rows:
        by_event.setdefault(r["event"], set()).add(r["split"])
    assert all(len(v) == 1 for v in by_event.values()) and len(rows) == 40
    assert all(r["hard"] == 1 for r in rows if r["label"] == 0) and all(r["hard"] == 0 for r in rows if r["label"] == 1)
