"""Shared overlay percentile radar for Kairat position groups."""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Set

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from name_map import get_display_name, league_player_name

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
OUT_DIR = ROOT / "results" / "figures" / "player_benchmarks"

# Included in midfield visuals despite being just under the default 300-minute cut-off.
EXTRA_MIDFIELD_PLAYERS = {"Ofri Arad"}

LEAGUE_METRIC_COLUMNS = [
    "shots_p90",
    "xg_p90",
    "box_touches_p90",
    "shot_assists_p90",
    "goal_assists_p90",
    "passes_into_box_p90",
    "progressive_passes_p90",
    "progressive_carries_p90",
    "pressures_p90",
    "interceptions_p90",
    "clearances_p90",
    "obv_total_p90",
]
METRICS = [(f"{col}_pct", col) for col in LEAGUE_METRIC_COLUMNS]

MIDFIELD_POSITIONS = {
    "Center Attacking Midfield",
    "Left Attacking Midfield",
    "Right Attacking Midfield",
    "Left Defensive Midfield",
    "Right Defensive Midfield",
    "Center Defensive Midfield",
    "Left Center Midfield",
    "Right Center Midfield",
    "Left Midfield",
    "Right Midfield",
}

DEFENDER_POSITIONS = {
    "Center Back",
    "Left Center Back",
    "Right Center Back",
    "Left Back",
    "Right Back",
    "Left Wing Back",
    "Right Wing Back",
}

ATTACKER_POSITIONS = {
    "Left Wing",
    "Right Wing",
    "Center Forward",
    "Left Center Forward",
    "Right Center Forward",
}


def percentile_rank(series: pd.Series, value: float) -> float:
    return float((series <= value).mean() * 100.0)


def _position_pool_for(position: str) -> set[str]:
    if position in MIDFIELD_POSITIONS:
        return MIDFIELD_POSITIONS
    if position in ATTACKER_POSITIONS:
        return ATTACKER_POSITIONS
    if position in DEFENDER_POSITIONS:
        return DEFENDER_POSITIONS
    return {position}


def build_percentile_row(
    league: pd.DataFrame,
    player_name: str,
    *,
    min_pool_minutes: int = 300,
) -> dict:
    player_rows = league[(league["team"] == "Kairat") & (league["player"] == player_name)]
    if player_rows.empty:
        raise ValueError(f"Player not found in league table: {player_name}")
    player = player_rows.iloc[0]
    pool_positions = _position_pool_for(str(player["position"]))
    pool = league[
        (league["minutes"] >= min_pool_minutes) & (league["position"].isin(pool_positions))
    ].copy()
    row = {
        "player": player_name,
        "team": "Kairat",
        "position": player["position"],
        "minutes": float(player["minutes"]),
        "peer_pool_size": len(pool),
    }
    for col in LEAGUE_METRIC_COLUMNS:
        series = pool[col].fillna(pool[col].median())
        val = player[col]
        if pd.isna(val):
            val = series.median()
        row[f"{col}_pct"] = round(percentile_rank(series, float(val)), 2)
    return row


def load_kairat_percentiles(
    min_minutes: int = 300,
    extra_players: Optional[Set[str]] = None,
    *,
    league_file: Optional[Path] = None,
    dynamic_file: Optional[Path] = None,
) -> pd.DataFrame:
    """Percentiles from league_player_metrics; squad roster from kairat_dynamic_metrics."""
    extra_players = extra_players or set()
    league_path = league_file or LEAGUE_FILE
    dynamic_path = dynamic_file or DYNAMIC_FILE

    league = pd.read_csv(league_path)
    dynamic_players = pd.read_csv(dynamic_path, usecols=["player"])["player"].astype(str)
    squad = {league_player_name(p) for p in dynamic_players}
    kairat = league[(league["team"] == "Kairat") & (league["player"].isin(squad))].copy()

    eligible = kairat[
        (kairat["minutes"] >= min_minutes) | kairat["player"].isin(extra_players)
    ]["player"].unique()

    rows = [
        build_percentile_row(league, str(name), min_pool_minutes=min_minutes)
        for name in sorted(eligible)
    ]
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def _align_polar_tick_labels(ax, angles: list[float], label_fontsize: int, pad: float) -> None:
    """Rotate each axis label to follow the spoke and reduce overlap."""
    for tick, angle in zip(ax.get_xticklabels(), angles):
        deg = np.degrees(angle) % 360
        rotation = deg - 90
        if 90 < deg < 270:
            rotation += 180
        tick.set_rotation(rotation)
        tick.set_rotation_mode("anchor")
        tick.set_fontsize(label_fontsize)
        tick.set_color("#222")
        ha = "left" if 90 < deg < 270 else "right"
        if abs(deg - 90) < 12 or abs(deg - 270) < 12:
            ha = "center"
        tick.set_horizontalalignment(ha)
        tick.set_verticalalignment("center")
    ax.tick_params(axis="x", pad=pad)


def plot_overlay_radar(
    subset: pd.DataFrame,
    title: str,
    out_file: Path,
    *,
    metric_pairs=None,
    axis_labels=None,
    figsize=(11, 11),
    label_fontsize: int = 8,
    label_pad: float = 12,
    legend_below: bool = False,
) -> None:
    if subset.empty:
        raise ValueError(f"No players to plot for: {title}")

    pairs = metric_pairs or METRICS
    missing = [c for c, _ in pairs if c not in subset.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if axis_labels is not None:
        labels = axis_labels
    else:
        labels = [lbl for _, lbl in pairs]
    n = len(labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles_closed = angles + angles[:1]

    fig, ax = plt.subplots(figsize=figsize, subplot_kw={"projection": "polar"}, dpi=200)
    fig.patch.set_facecolor("#efefef")
    ax.set_facecolor("#efefef")

    base = [50.0] * n + [50.0]
    ax.plot(
        angles_closed,
        base,
        linestyle="--",
        linewidth=2,
        color="gray",
        alpha=0.85,
        label="Squad Median (50th)",
    )

    cmap = plt.get_cmap("tab10", max(len(subset), 1))
    for i, (_, row) in enumerate(subset.sort_values("player").iterrows()):
        vals = [float(row[c]) for c, _ in pairs]
        vals += vals[:1]
        color = cmap(i)
        display = row.get("short_name") or get_display_name(row["player"])
        label = f"{display} ({row['position']})"
        ax.plot(angles_closed, vals, linewidth=2.2, color=color, label=label)
        ax.fill(angles_closed, vals, color=color, alpha=0.10)

    ax.set_xticks(angles)
    ax.set_xticklabels(labels)
    _align_polar_tick_labels(ax, angles, label_fontsize, label_pad)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(["20", "40", "60", "80", "100"], fontsize=8, color="#666")
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.35)
    ax.set_title(title, fontsize=15, fontweight="bold", pad=36, color="#222")

    if legend_below:
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.14),
            ncol=min(len(subset), 3),
            fontsize=8,
            frameon=True,
        )
        layout_rect = [0.06, 0.16, 0.94, 0.90]
    else:
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.02), fontsize=9, frameon=True)
        layout_rect = [0.02, 0.02, 0.82, 0.95]

    out_file.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout(rect=layout_rect)
    plt.savefig(out_file, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none", pad_inches=0.35)
    plt.close()
    print(f"Saved: {out_file}")
