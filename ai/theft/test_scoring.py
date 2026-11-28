import pytest
from scoring import theft_probability, verdict, windows

ID2LABEL = {0: "Normal_Videos_event", 1: "Shoplifting", 2: "Robbery", 3: "Fighting"}


def test_theft_probability_adds_only_theft_classes():
    assert theft_probability([0.1, 0.3, 0.2, 0.4], ID2LABEL) == pytest.approx(0.5)


def test_windows_cover_the_whole_video():
    assert windows(30, 10) == [(0, 30)]  # 3 s : une seule fenêtre
    spans = windows(160, 10)  # 16 s à 10 images par seconde
    assert spans[0] == (0, 50) and spans[-1] == (110, 160)
    assert all(b - a == 50 for a, b in spans)


def test_empty_video_is_refused():
    with pytest.raises(ValueError):
        windows(0, 25)


def test_verdict_uses_the_strongest_window():
    assert verdict([0.1, 0.7, 0.2]) == {"score": 0.7, "vol": True, "fenetres_au_dessus": 1, "fenetres": 3}
    assert verdict([0.49])["vol"] is False
