"""
Project Kairat players' season-average playstyle vectors onto the same PCA as
``fig_playstyle_centroids_and_variance`` (per-90 feature set).

Player rows are in *individual* per-90 units; team rows are *team totals* per
team-minute. Before applying the same StandardScaler + PCA transform as for
team-match rows, additive ``*_per90`` / ``*_per100actions`` features are
multiplied by a team-vs-player scale (default 11) so magnitudes are comparable
to team-level vectors. ``pass_completion_rate`` and ``mean_start_x_actions``
are left on the same scale as team data (factor 1).

Shows only the Kairat team centroid (ringed) plus the top-N players by minutes
as labeled points — no other teams' match clouds.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from features.playstyle_features_common import EXTRA_STYLE_COLS, select_playstyle_feature_columns
from features.role_lineup_balance_analysis import playing_time_and_positions_one_match
from features.team_playstyle_features import (
    TeamMatchAgg,
    aggregate_players_match,
    load_events,
    merge_team_match_agg,
    team_match_agg_to_measure_dict,
)
from features.paths import PLAYSTYLE_FIGURES, PLAYSTYLE_PROCESSED

from .team_playstyle_combined_viz import format_pc_axis_label, prepare_matrix


def player_to_team_scale_vector(
    cols: list[str],
    *,
    additive_scale: float,
) -> np.ndarray:
    """Per-feature multipliers to align player rates with team-row feature scale.

    Team-match per-90 values aggregate roughly the whole outfield; individual
    per-90 values are one player's rate. For additive count-like columns we
    multiply by ``additive_scale`` (default 11) before the scaler fitted on
    team rows. Style extras that are already comparable (completion rate,
    mean start x) use factor 1.

    Args:
        cols: Feature column names in PCA order.
        additive_scale: Factor for ``*_per90`` / ``*_per100actions`` columns.

    Returns:
        1D array of length ``len(cols)`` with one scale factor per column.
    """
    extras = set(EXTRA_STYLE_COLS)
    k = np.ones(len(cols), dtype=float)
    for i, c in enumerate(cols):
        if c in extras:
            k[i] = 1.0
        elif c.endswith("_per90") or c.endswith("_per100actions"):
            k[i] = float(additive_scale)
        else:
            k[i] = 1.0
    return k


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--match-csv",
        type=Path,
        default=PLAYSTYLE_PROCESSED / "team_match_features.csv",
    )
    p.add_argument(
        "--aggregate-csv",
        type=Path,
        default=PLAYSTYLE_PROCESSED / "team_aggregate_features.csv",
    )
    p.add_argument(
        "--matches-csv",
        type=Path,
        default=Path("data/matches.csv"),
        help="Match list with statsbomb ids and home/away.",
    )
    p.add_argument(
        "--events-dir",
        type=Path,
        default=Path("data/statsbomb/league_phase"),
    )
    p.add_argument(
        "--statsbomb-column",
        type=str,
        default="statsbomb",
    )
    p.add_argument(
        "--figures-dir",
        type=Path,
        default=PLAYSTYLE_FIGURES,
    )
    p.add_argument(
        "--output-tag",
        type=str,
        default="per90_mins",
        help="Subfolder under figures-dir (same tag as combined viz run).",
    )
    p.add_argument(
        "--feature-set",
        type=str,
        default="per90",
        choices=["per90", "per100actions"],
    )
    p.add_argument("--no-style-extras", action="store_true")
    p.add_argument("--team", type=str, default="Kairat")
    p.add_argument("--top-n", type=int, default=15, help="Players with most minutes to label.")
    p.add_argument(
        "--output-name",
        type=str,
        default="fig_kairat_players_on_team_pca.png",
        help="PNG filename under figures-dir/output-tag/.",
    )
    p.add_argument(
        "--additive-scale",
        type=float,
        default=11.0,
        help=(
            "Multiply additive *_per90 / *_per100actions player features by this "
            "before scaler+PCA so player vectors match team-row scale (default: 11)."
        ),
    )
    return p.parse_args()


def _build_kairat_player_season_rows(
    *,
    matches_meta: pd.DataFrame,
    events_dir: Path,
    statsbomb_column: str,
    team_name: str,
) -> tuple[dict[str, TeamMatchAgg], dict[str, float]]:
    """Aggregate per-player TeamMatchAgg and minutes across all matches involving ``team_name``."""
    season: dict[str, TeamMatchAgg] = defaultdict(TeamMatchAgg)
    minutes_by_player: dict[str, float] = defaultdict(float)

    if not {"home", "away"}.issubset(matches_meta.columns):
        raise KeyError("matches CSV must have home and away columns")

    sub = matches_meta[
        (matches_meta["home"] == team_name) | (matches_meta["away"] == team_name)
    ].copy()
    if sub.empty:
        raise ValueError(f"No rows where home/away == {team_name!r}")

    missing: list[str] = []
    for _, r in sub.iterrows():
        mid = str(r[statsbomb_column])
        path = events_dir / f"{mid}.json"
        if not path.exists():
            missing.append(path.name)
            continue
        events = load_events(path)
        mins_dict, _ = playing_time_and_positions_one_match(events, team_name)
        for pname, m in mins_dict.items():
            minutes_by_player[pname] += float(m)

        per_p = aggregate_players_match(events, team_name)
        for pname, agg in per_p.items():
            merge_team_match_agg(season[pname], agg)

    if missing:
        print(f"Warning: {len(missing)} missing JSON files (e.g. {missing[:3]})")

    return dict(season), minutes_by_player


def main() -> None:
    args = parse_args()
    for pth in (args.match_csv, args.aggregate_csv, args.matches_csv):
        if not pth.exists():
            raise FileNotFoundError(pth)

    match_df = pd.read_csv(args.match_csv)
    agg_df = pd.read_csv(args.aggregate_csv)
    matches_meta = pd.read_csv(args.matches_csv)

    include_extras = not args.no_style_extras
    cols = select_playstyle_feature_columns(
        match_df, args.feature_set, include_style_extras=include_extras
    )
    missing = [c for c in cols if c not in match_df.columns or c not in agg_df.columns]
    if missing:
        raise KeyError(f"Missing columns for PCA: {missing}")

    Xm_raw = prepare_matrix(match_df, cols)
    Xa_raw = prepare_matrix(agg_df, cols)

    scaler = StandardScaler()
    scaler.fit(Xm_raw)
    Xm = scaler.transform(Xm_raw)
    Xa = scaler.transform(Xa_raw)

    pca = PCA(n_components=2, random_state=0)
    pca.fit(Xm)

    team_names = agg_df["team_name"].astype(str).values
    k_mask = team_names == args.team
    if not k_mask.any():
        raise ValueError(f"Team {args.team!r} not in aggregate CSV.")
    k_idx = int(np.flatnonzero(k_mask)[0])
    XYa = pca.transform(Xa)
    kairat_c_xy = np.array([XYa[k_idx, 0], XYa[k_idx, 1]])

    season_aggs, minutes_by_player = _build_kairat_player_season_rows(
        matches_meta=matches_meta,
        events_dir=args.events_dir,
        statsbomb_column=args.statsbomb_column,
        team_name=args.team,
    )

    player_rows: list[dict[str, Any]] = []
    player_names: list[str] = []
    for pname, agg in season_aggs.items():
        m = minutes_by_player.get(pname, 0.0)
        if m <= 0:
            continue
        meas = team_match_agg_to_measure_dict(agg, float(m))
        meas["player"] = pname
        player_rows.append(meas)
        player_names.append(pname)

    if not player_rows:
        raise ValueError("No player rows with positive minutes for Kairat.")

    pdf = pd.DataFrame(player_rows)
    Xp_raw = prepare_matrix(pdf, cols)
    scale_vec = player_to_team_scale_vector(cols, additive_scale=args.additive_scale)
    Xp_raw_team_equiv = Xp_raw * scale_vec
    Xp = scaler.transform(Xp_raw_team_equiv)
    XYp = pca.transform(Xp)

    pdf["_pc1"] = XYp[:, 0]
    pdf["_pc2"] = XYp[:, 1]
    pdf["_minutes"] = [minutes_by_player.get(n, 0.0) for n in pdf["player"]]
    pdf = pdf.sort_values("_minutes", ascending=False).head(args.top_n)

    out_dir = args.figures_dir / args.output_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / args.output_name

    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(
        kairat_c_xy[0],
        kairat_c_xy[1],
        s=220,
        c="#2c5282",
        edgecolors="black",
        linewidths=1.8,
        zorder=6,
        label=f"{args.team} (team centroid)",
    )
    ax.scatter(
        kairat_c_xy[0],
        kairat_c_xy[1],
        s=320,
        facecolors="none",
        edgecolors="black",
        linewidths=2.0,
        zorder=7,
    )

    ax.scatter(
        pdf["_pc1"].values,
        pdf["_pc2"].values,
        s=70,
        c="#285e61",
        edgecolors="white",
        linewidths=0.5,
        zorder=5,
        alpha=0.92,
        label=(
            f"Top {args.top_n} players (season per-90, ×{args.additive_scale:g} "
            "additive → team scale; extras ×1)"
        ),
    )

    for _, r in pdf.iterrows():
        ax.annotate(
            str(r["player"]),
            (float(r["_pc1"]), float(r["_pc2"])),
            textcoords="offset points",
            xytext=(4, 4),
            fontsize=7,
            alpha=0.95,
            zorder=8,
        )

    ax.set_title(
        f"Playstyle PCA: {args.team} centroid + top {args.top_n} by minutes "
        f"({args.feature_set}; player additive features scaled to team-equivalent)"
    )
    ax.set_xlabel(format_pc_axis_label(0, pca, cols), fontsize=7)
    ax.set_ylabel(format_pc_axis_label(1, pca, cols), fontsize=7)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
