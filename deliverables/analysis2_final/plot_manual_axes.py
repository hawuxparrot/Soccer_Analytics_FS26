#!/usr/bin/env python3
"""
Plot manual Dominance × Verticality maps (all teams + Kairat highlighted).

Writes (same filenames as previous PCA deliverables for drop-in replacement):
- fig_playstyle_centroids_and_variance.png
- fig_pca_clusters.png
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--highlight-team", type=str, default="Kairat")
    return p.parse_args()


def distinct_team_colors(n_teams: int) -> list:
    pool: list = []
    for name in ("tab20", "tab20b", "Set3", "Pastel2", "Dark2"):
        cm = matplotlib.colormaps[name]
        if hasattr(cm, "colors"):
            pool.extend(list(cm.colors))
        else:
            for i in range(12):
                pool.append(cm(i / 11.0))
    if n_teams <= len(pool):
        return pool[:n_teams]
    cmap = matplotlib.colormaps["gist_rainbow"]
    extra = [cmap(i / max(n_teams - len(pool) - 1, 1)) for i in range(n_teams - len(pool))]
    return pool + extra


def _annotate(ax: plt.Axes, x: float, y: float, label: str, *, dx: float = 6, dy: float = 6) -> None:
    ax.annotate(
        label,
        (x, y),
        xytext=(dx, dy),
        textcoords="offset points",
        fontsize=9,
        weight="bold",
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75),
        zorder=20,
    )


def main() -> None:
    args = parse_args()
    out = args.out_dir
    df = pd.read_csv(out / "team_match_manual_axes.csv")
    cent = pd.read_csv(out / "team_centroids_manual_axes.csv")

    # --- Plot 1: all match clouds + team centroids
    team_names_sorted = sorted(cent["team_name"].astype(str).unique())
    palette = distinct_team_colors(len(team_names_sorted))
    team_to_color = {t: palette[i] for i, t in enumerate(team_names_sorted)}
    match_color_rgba = [team_to_color.get(str(t), (0.3, 0.3, 0.3, 1.0)) for t in df["team_name"]]

    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(
        df["dominance_score"].values,
        df["verticality_score"].values,
        c=match_color_rgba,
        alpha=0.18,
        s=14,
        linewidths=0,
        zorder=1,
    )
    for _, r in cent.iterrows():
        tn = str(r["team_name"])
        col = team_to_color.get(tn, (0.2, 0.2, 0.2, 1.0))
        ax.scatter(
            float(r["dominance_score"]),
            float(r["verticality_score"]),
            c=[col],
            s=120,
            marker="o",
            edgecolors="white",
            linewidths=0.6,
            zorder=5,
        )
        if tn == args.highlight_team:
            ax.scatter(
                float(r["dominance_score"]),
                float(r["verticality_score"]),
                s=220,
                facecolors="none",
                edgecolors="black",
                linewidths=1.8,
                zorder=6,
            )

    # Label a small curated set of teams/points (requested).
    cent2 = cent.copy()
    cent2["team_name"] = cent2["team_name"].astype(str)
    # 1) Manchester City
    mc = cent2[cent2["team_name"].str.lower().str.contains("manchester city|man city")]
    if not mc.empty:
        r = mc.iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), str(r["team_name"]))
    # 2) Kairat
    kk = cent2[cent2["team_name"] == args.highlight_team]
    if not kk.empty:
        r = kk.iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), args.highlight_team, dx=8, dy=-14)
    # 3) Lowest dominance
    if not cent2.empty:
        r = cent2.sort_values("dominance_score", ascending=True).iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), f"Lowest dominance: {r['team_name']}", dx=8, dy=8)
    # 4) Highest dominance
    if not cent2.empty:
        r = cent2.sort_values("dominance_score", ascending=False).iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), f"Highest dominance: {r['team_name']}", dx=8, dy=8)
    # 5) Lowest verticality (main cluster proxy)
    if not cent2.empty:
        r = cent2.sort_values("verticality_score", ascending=True).iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), f"Lowest verticality: {r['team_name']}", dx=8, dy=8)
    # 6) Highest verticality
    if not cent2.empty:
        r = cent2.sort_values("verticality_score", ascending=False).iloc[0]
        _annotate(ax, float(r["dominance_score"]), float(r["verticality_score"]), f"Highest verticality: {r['team_name']}", dx=8, dy=8)

    ax.set_title(f"Manual playstyle map: Dominance × Verticality ({args.highlight_team} ringed)")
    ax.set_xlabel("Dominance (FA score; higher = more dominant/territorial/pressing)")
    ax.set_ylabel("Verticality / Tempo (FA score; higher = more direct/fast)")
    fig.tight_layout()
    fig.savefig(out / "fig_playstyle_centroids_and_variance.png", dpi=150, bbox_inches="tight")
    plt.close(fig)

    # --- Plot 2: match-level map, highlight Kairat and annotate
    fig2, ax2 = plt.subplots(figsize=(9, 6.8))
    ax2.scatter(
        df["dominance_score"].values,
        df["verticality_score"].values,
        c="steelblue",
        alpha=0.25,
        s=18,
        linewidths=0,
        zorder=1,
    )
    hi = df[df["team_name"].astype(str) == args.highlight_team].copy()
    if not hi.empty:
        ax2.scatter(
            hi["dominance_score"].values,
            hi["verticality_score"].values,
            s=70,
            facecolors="none",
            edgecolors="black",
            linewidths=1.4,
            zorder=5,
            label=args.highlight_team,
        )
        for _, r in hi.iterrows():
            opp = str(r.get("opponent_name", "") or "")
            date = str(r.get("date", "") or "")
            ha = str(r.get("home_away", "") or "")
            vs_at = "vs" if ha.lower() == "home" else "@"
            label = " ".join(x for x in (date, vs_at, opp) if x)
            ax2.annotate(
                label,
                (float(r["dominance_score"]), float(r["verticality_score"])),
                xytext=(5, 5),
                textcoords="offset points",
                fontsize=6,
                alpha=0.9,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.65),
                zorder=10,
            )

    ax2.set_title("Team-match playstyle map (manual axes)")
    ax2.set_xlabel("Dominance (FA score)")
    ax2.set_ylabel("Verticality / Tempo (FA score)")
    fig2.tight_layout()
    fig2.savefig(out / "fig_pca_clusters.png", dpi=150, bbox_inches="tight")
    plt.close(fig2)

    print(f"Wrote {out / 'fig_playstyle_centroids_and_variance.png'}")
    print(f"Wrote {out / 'fig_pca_clusters.png'}")


if __name__ == "__main__":
    main()

