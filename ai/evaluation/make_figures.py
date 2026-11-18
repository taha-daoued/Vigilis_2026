"""Figures du rapport, générées UNIQUEMENT à partir des mesures brutes de reports/data/ (aucune valeur saisie à la main).
Usage (depuis ai/) : python evaluation/make_figures.py
"""
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import roc_curve  # noqa: E402

DATA, FIG = Path("../reports/data"), Path("../reports/figures")
BLUE, ORANGE, GREY, RED, GREEN = "#2563eb", "#ea580c", "#64748b", "#dc2626", "#16a34a"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 130,
                     "axes.titleweight": "bold", "axes.titlesize": 11})


def jl(name):
    return json.load(open(DATA / name, encoding="utf-8"))


def fig_latency():
    cam, mod, conc, back = jl("latency_camera.json"), jl("latency_models.json"), jl("latency_concurrent.json"), jl("latency_backend.json")
    items = [  # (libellé, millisecondes, couleur)
        ("Webcam : retard AVANT correctif", cam["retard_max_estime_ms"], RED),
        ("Webcam : retard APRÈS correctif", cam["apres_correctif"]["age_median_avec_traitement_300ms_ms"], GREEN),
        ("Pose seule (médiane)", mod["pose_seule_ms"]["median"], BLUE),
        ("Pose + VideoMAE en parallèle (médiane)", conc["pose_ms"]["median"], ORANGE),
        ("Envoi POST /incidents (médiane)", back["post_incidents_ms"]["median"], BLUE),
        ("Envoi POST /incidents (p95)", back["post_incidents_ms"]["p95"], BLUE),
        ("VideoMAE : une fenêtre, fp32 (médiane)", mod["videomae_fp32_ms"]["median"], ORANGE),
        ("VideoMAE : une fenêtre, int8 (médiane)", mod["videomae_int8_ms"]["median"], GREY),
    ]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    labels = [i[0] for i in items][::-1]
    vals = [i[1] for i in items][::-1]
    ax.barh(labels, vals, color=[i[2] for i in items][::-1])
    ax.set_xscale("log")
    ax.axvline(3000, color=RED, ls="--", lw=1)
    ax.text(3000, len(items) - 0.4, " objectif 3 s", color=RED, fontsize=8, va="bottom")
    for y, v in enumerate(vals):
        ax.text(v * 1.08, y, f"{v:,.0f} ms".replace(",", " "), va="center", fontsize=8)
    ax.set_xlabel("millisecondes (échelle logarithmique)")
    ax.set_title("Latences mesurées sur ce PC (CPU, sans GPU)")
    ax.set_xlim(10, 40000)
    fig.tight_layout()
    fig.savefig(FIG / "latence_composants.png")
    plt.close(fig)


def fig_violence():
    rows = list(csv.DictReader(open(DATA / "violence_scores.csv", encoding="utf-8")))
    y = np.array([int(r["label"]) for r in rows])
    pv, pb = np.array([float(r["prob_videomae"]) for r in rows]), np.array([float(r["prob_baseline"]) for r in rows])
    summ = jl("violence_summary.json")
    sweep = [r for r in csv.DictReader(open(DATA / "violence_thresholds.csv", encoding="utf-8")) if r["modele"].startswith("VideoMAE")]
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
    for p, name, c, auc in ((pv, "VideoMAE affiné", BLUE, summ["VideoMAE"]["AUC_ROC"]), (pb, "Baseline mouvement", ORANGE, summ["baseline"]["AUC_ROC"])):
        f, t, _ = roc_curve(y, p)
        ax[0].plot(f, t, color=c, lw=2, label=f"{name} (AUC {auc:.3f})")
    ax[0].plot([0, 1], [0, 1], color=GREY, ls=":")
    ax[0].set_xlabel("taux de fausses alertes (vidéos normales)")
    ax[0].set_ylabel("taux de violences détectées")
    ax[0].set_title("Courbe ROC, test RLVS (300 vidéos)")
    ax[0].legend(loc="lower right")
    thr = [float(r["seuil"]) for r in sweep]
    for key, c, lab in (("precision", BLUE, "précision"), ("rappel", GREEN, "rappel"), ("specificite", ORANGE, "spécificité")):
        ax[1].plot(thr, [float(r[key]) for r in sweep], color=c, lw=2, label=lab)
    ax[1].axvline(0.5, color=RED, ls="--", lw=1)
    ax[1].text(0.51, 0.52, "seuil retenu 0,5\n(fixé avant la mesure)", color=RED, fontsize=8)
    ax[1].set_ylim(0.5, 1.01)
    ax[1].set_xlabel("seuil de décision")
    ax[1].set_title("VideoMAE : effet du seuil (lecture seule)")
    ax[1].legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(FIG / "violence_roc_seuils.png")
    plt.close(fig)


def fig_confusions():
    v, f = jl("violence_summary.json"), jl("fall_summary.json")
    mats = [("Violence : VideoMAE\n(test RLVS, 300 vidéos)", v["VideoMAE"], ("violence", "normal")),
            ("Violence : baseline\n(même test)", v["baseline"], ("violence", "normal")),
            ("Chute : règles figées, 2 s\n(GMDCSA24, sujet 4, 37 vidéos)", f["final|fige_2s (jeu public)"], ("chute", "normale")),
            ("Chute : règles figées, 2 s\n(GMDCSA24, réglage, 123 vidéos)", f["dev|fige_2s (jeu public)"], ("chute", "normale"))]
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.6))
    for ax, (title, m, (pos, neg)) in zip(axes, mats):
        grid = np.array([[m["TP"], m["FN"]], [m["FP"], m["TN"]]])
        ax.imshow(grid, cmap="Blues", vmin=0, vmax=max(grid.max(), 1))
        for (i, j), val in np.ndenumerate(grid):
            ax.text(j, i, str(val), ha="center", va="center", fontsize=14, color="white" if val > grid.max() / 2 else "black")
        ax.set_xticks([0, 1], [f"détecté {pos}", f"non détecté"], fontsize=8)
        ax.set_yticks([0, 1], [f"vrai : {pos}", f"vrai : {neg}"], fontsize=8)
        ax.set_title(title, fontsize=9)
        ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "matrices_confusion.png")
    plt.close(fig)


def fig_fall():
    s = jl("fall_summary.json")
    names = [("fige_2s (jeu public)", "règles figées, 2 s"), ("regle_2s", "règles par défaut, 2 s"), ("fige_5s", "règles figées, 5 s"), ("defaut_5s (direct actuel)", "règles par défaut, 5 s\n(réglage du direct)")]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    w = 0.38
    for k, (split, c, lab) in enumerate((("dev", GREY, "réglage (sujets 1-3, 62 chutes)"), ("final", BLUE, "sujet 4 (17 chutes)"))):
        vals = [s[f"{split}|{n}"]["rappel"] for n, _ in names]
        lo = [v - s[f"{split}|{n}"]["rappel_IC95"][0] for v, (n, _) in zip(vals, names)]
        hi = [s[f"{split}|{n}"]["rappel_IC95"][1] - v for v, (n, _) in zip(vals, names)]
        ax.bar(np.arange(len(names)) + (k - 0.5) * w, vals, w, yerr=[lo, hi], color=c, label=lab, capsize=3)
    ax.axhline(0.8, color=RED, ls="--", lw=1)
    ax.text(len(names) - 0.55, 0.81, "cible proposée 0,80", color=RED, fontsize=8, ha="right")
    ax.set_xticks(range(len(names)), [lab for _, lab in names], fontsize=8)
    ax.set_ylabel("rappel (chutes détectées)")
    ax.set_ylim(0, 1)
    ax.set_title("Chute : rappel sur GMDCSA24 (barres = intervalle de confiance à 95 %)")
    ax.legend(loc="upper right", fontsize=8)
    ax.text(0.01, 0.97, "À 5 s d'immobilité le jeu ne convient pas : les vidéos ne montrent la personne au sol que 2 à 4 s.",
            transform=ax.transAxes, fontsize=7.5, va="top", color=GREY)
    fig.tight_layout()
    fig.savefig(FIG / "chute_rappel.png")
    plt.close(fig)


def fig_pose():
    p = jl("pose_summary.json")["par_posture"]
    order = [k for k in ("debout", "couche") if k in p]
    fig, ax = plt.subplots(1, 2, figsize=(8.5, 3.4))
    ax[0].bar(order, [p[k]["sans_identifiant_pct"] for k in order], color=[BLUE, ORANGE][: len(order)])
    ax[0].set_ylabel("% de détections sans identifiant")
    ax[0].set_ylim(0, 21)
    ax[0].set_title("Suivi : identifiant perdu")
    ax[1].bar(order, [p[k]["torse_exploitable_pct"] for k in order], color=[BLUE, ORANGE][: len(order)])
    ax[1].set_ylim(0, 112)
    ax[1].axhline(90, color=RED, ls="--", lw=1)
    ax[1].set_ylabel("% de détections avec tronc exploitable")
    ax[1].set_title("Pose : épaules et hanches visibles")
    for a in ax:
        for r in a.patches:
            a.text(r.get_x() + r.get_width() / 2, r.get_height() + 1, f"{r.get_height():.1f}", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "pose_suivi.png")
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    for f in (fig_latency, fig_violence, fig_confusions, fig_fall, fig_pose):
        f()
        print("ok", f.__name__)
